"""Teste la logique de canal/exclusivité avec un lecteur factice — jamais le
vrai lecteur (`_SoundDevicePlayer`), pour ne jamais produire de son audible
pendant les tests. Cf. outputs/audio.py et .dev/DECISIONS.md DEC-08.
"""

import asyncio
import io

import numpy as np
import pytest
import soundfile as sf

from packs.audio import engine as audio, files as audio_files


@pytest.fixture(autouse=True)
def _clear_audio_cache():
    audio._cache.clear()
    yield
    audio._cache.clear()


def test_resolve_audio_path_keeps_absolute_paths_as_is():
    assert audio.resolve_audio_path("/chemin/vers/son.mp3") == "/chemin/vers/son.mp3"


def test_resolve_audio_path_resolves_relative_against_audio_files_dir():
    resolved = audio.resolve_audio_path("cues/boom.wav")
    assert resolved == str(audio_files.AUDIO_FILES_DIR / "cues" / "boom.wav")


def test_list_files_lists_directories_and_audio_files_only(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    (tmp_path / "cues").mkdir()
    (tmp_path / "boom.wav").write_bytes(b"")
    (tmp_path / "notes.txt").write_bytes(b"")  # non-audio, doit être ignoré

    listing = audio.list_files("")

    names = {e["name"] for e in listing["entries"]}
    assert names == {"cues", "boom.wav"}
    assert listing["parent"] is None
    assert listing["current"] == ""


def test_list_files_navigates_into_subdirectory(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    (tmp_path / "cues").mkdir()
    (tmp_path / "cues" / "boom.wav").write_bytes(b"")

    listing = audio.list_files("cues")

    assert listing["current"] == "cues"
    assert listing["parent"] == ""
    assert [e["name"] for e in listing["entries"]] == ["boom.wav"]


def test_list_files_rejects_path_traversal_outside_base_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "audio")
    (tmp_path / "audio").mkdir()

    try:
        audio.list_files("../../etc")
    except audio.InvalidAudioPathError:
        pass
    else:
        raise AssertionError("aurait dû lever InvalidAudioPathError")


def _wav(frames: int) -> bytes:
    """Un vrai son, reconnaissable à sa longueur : un contenu qui ne se lit pas est refusé."""
    buffer = io.BytesIO()
    sf.write(buffer, np.zeros(frames), 8000, format="WAV")
    return buffer.getvalue()


def test_save_uploaded_file_writes_to_audio_files_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    name = audio.save_uploaded_file("Mon Son.wav", _wav(10))

    assert name == "Mon_Son.wav"  # espaces remplacés, comme padloom v1
    assert (tmp_path / "Mon_Son.wav").read_bytes() == _wav(10)


def test_save_uploaded_file_never_overwrites_renames_with_suffix(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    first = audio.save_uploaded_file("son.wav", _wav(1))
    second = audio.save_uploaded_file("son.wav", _wav(2))
    third = audio.save_uploaded_file("son.wav", _wav(3))

    assert (first, second, third) == ("son.wav", "son_1.wav", "son_2.wav")
    assert (tmp_path / "son.wav").read_bytes() == _wav(1)
    assert (tmp_path / "son_1.wav").read_bytes() == _wav(2)
    assert (tmp_path / "son_2.wav").read_bytes() == _wav(3)


def test_save_uploaded_file_rejects_unsupported_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    try:
        audio.save_uploaded_file("virus.exe", b"x")
    except audio.UnsupportedAudioFileError:
        pass
    else:
        raise AssertionError("aurait dû lever UnsupportedAudioFileError")
    assert list(tmp_path.iterdir()) == []


def test_save_uploaded_file_rejects_content_over_the_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(audio_files, "_MAX_UPLOAD_BYTES", 10)

    try:
        audio.save_uploaded_file("son.mp3", b"x" * 11)
    except audio.AudioFileTooLargeError:
        pass
    else:
        raise AssertionError("aurait dû lever AudioFileTooLargeError")


def test_save_uploaded_file_strips_directory_components_from_filename(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    name = audio.save_uploaded_file("../../etc/son.wav", _wav(1))

    assert name == "son.wav"
    assert (tmp_path / "son.wav").exists()
    assert not (tmp_path.parent / "etc").exists()


class _FakePlayer:
    def __init__(self, duration: float = 0.05):
        self.played: list[str] = []
        self.duration = duration

    async def play(
        self,
        file_path: str,
        widget_id: int | None = None,
        channel: str = "principal",
        start_at: float = 0.0,
        volume: float = 1.0,
        on_ready=None,
    ) -> None:
        self.played.append(file_path)
        await asyncio.sleep(self.duration)


async def test_exclusive_mode_cancels_the_previous_playback(monkeypatch):
    fake = _FakePlayer()
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    task1 = asyncio.create_task(audio.play("a.mp3", channel="principal", mode="exclusive"))
    await asyncio.sleep(0.01)  # laisser la première lecture démarrer
    task2 = asyncio.create_task(audio.play("b.mp3", channel="principal", mode="exclusive"))
    await asyncio.sleep(0.1)

    assert task1.cancelled()
    assert task2.done() and not task2.cancelled()
    assert fake.played == ["a.mp3", "b.mp3"]


async def test_layer_mode_lets_both_play_concurrently(monkeypatch):
    fake = _FakePlayer()
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    await asyncio.gather(
        audio.play("a.mp3", channel="principal", mode="layer"),
        audio.play("b.mp3", channel="principal", mode="layer"),
    )

    assert sorted(fake.played) == ["a.mp3", "b.mp3"]


async def test_linked_task_survives_its_own_playback_starting(monkeypatch):
    # Régression : lier une tâche à la lecture qui la fait naître ne doit pas
    # l'annuler immédiatement (le nettoyage de l'ancien occupant du canal doit
    # se faire AVANT de rattacher la nouvelle tâche, pas après).
    fake = _FakePlayer(duration=0.02)
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    ran = {"value": False}

    async def linked_coro():
        await asyncio.sleep(0.01)
        ran["value"] = True

    linked = asyncio.create_task(linked_coro())
    await audio.play("a.mp3", channel="principal", mode="exclusive", linked_task=linked)
    await linked

    assert not linked.cancelled()
    assert ran["value"] is True


async def test_new_exclusive_playback_cancels_linked_tasks_of_the_previous_one(monkeypatch):
    fake = _FakePlayer(duration=0.02)
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    ran = {"value": False}

    async def long_linked_coro():
        await asyncio.sleep(0.2)
        ran["value"] = True

    linked = asyncio.create_task(long_linked_coro())
    task1 = asyncio.create_task(
        audio.play("a.mp3", channel="principal", mode="exclusive", linked_task=linked)
    )
    await asyncio.sleep(0.005)  # laisser la première lecture + sa tâche liée démarrer

    task2 = asyncio.create_task(audio.play("b.mp3", channel="principal", mode="exclusive"))
    await asyncio.gather(task1, task2, return_exceptions=True)
    await asyncio.sleep(0.01)

    assert linked.cancelled()
    assert ran["value"] is False


async def test_stop_cancels_playback_and_its_linked_tasks(monkeypatch):
    fake = _FakePlayer(duration=0.2)
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    ran = {"value": False}

    async def linked_coro():
        await asyncio.sleep(0.1)
        ran["value"] = True

    linked = asyncio.create_task(linked_coro())
    task = asyncio.create_task(
        audio.play("a.mp3", channel="principal", mode="exclusive", linked_task=linked)
    )
    await asyncio.sleep(0.01)  # laisser la lecture + sa tâche liée démarrer

    audio.stop("principal")
    await asyncio.gather(task, linked, return_exceptions=True)

    assert task.cancelled()
    assert linked.cancelled()
    assert ran["value"] is False


async def test_stop_on_inactive_channel_is_a_noop(monkeypatch):
    audio._channels.clear()
    audio.stop("jamais-utilisé")  # ne doit pas lever


async def test_different_channels_do_not_interfere(monkeypatch):
    fake = _FakePlayer()
    monkeypatch.setattr(audio, "_player", fake)
    audio._channels.clear()

    task1 = asyncio.create_task(audio.play("a.mp3", channel="chan1", mode="exclusive"))
    await asyncio.sleep(0.01)
    task2 = asyncio.create_task(audio.play("b.mp3", channel="chan2", mode="exclusive"))
    await asyncio.gather(task1, task2)

    assert not task1.cancelled()
    assert not task2.cancelled()


class _FakePauseablePlayer:
    """Simule un `_player` qui expose sa position/pause via `on_ready` (comme le
    vrai `_SoundDevicePlayer`) sans jamais toucher sounddevice/soundfile — pour
    tester status()/pause()/resume()/seek() (outputs/audio.py) indépendamment du
    vrai callback PortAudio, qui reste hors de portée des tests automatiques
    (cf. l'en-tête de ce fichier)."""

    def __init__(self, samplerate: int = 1000, total_frames: int = 5000):
        self.samplerate = samplerate
        self.total_frames = total_frames

    async def play(
        self,
        file_path: str,
        widget_id=None,
        channel: str = "principal",
        start_at: float = 0.0,
        volume: float = 1.0,
        on_ready=None,
    ) -> None:
        pb = audio._PlaybackState(samplerate=self.samplerate, total_frames=self.total_frames)
        pb.position = max(0, min(self.total_frames, int(start_at * self.samplerate)))
        pb.volume = volume
        if on_ready is not None:
            on_ready(pb)
        await asyncio.sleep(10)  # ne se termine jamais seul dans ce test, annulé explicitement


async def test_status_reports_stopped_playing_and_paused(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()

    assert audio.status("principal") == "stopped"

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)
    assert audio.status("principal") == "playing"

    audio.pause("principal")
    assert audio.status("principal") == "paused"

    audio.resume("principal")
    assert audio.status("principal") == "playing"

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert audio.status("principal") == "stopped"


async def test_current_widget_tracks_who_started_the_playback(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()

    assert audio.current_widget("principal") is None

    task = asyncio.create_task(audio.play("a.mp3", channel="principal", widget_id=7))
    await asyncio.sleep(0.01)
    assert audio.current_widget("principal") == 7

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert audio.current_widget("principal") is None


async def test_seek_clamps_position_within_the_file(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer(samplerate=1000, total_frames=5000))
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    audio.seek("principal", 2.5)
    assert audio._channels["principal"].playback.position == 2500

    audio.seek("principal", -10)  # clampé à 0
    assert audio._channels["principal"].playback.position == 0

    audio.seek("principal", 999)  # clampé à total_frames
    assert audio._channels["principal"].playback.position == 5000

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def test_pause_resume_seek_on_inactive_channel_are_noops():
    audio._channels.clear()
    audio.pause("jamais-utilisé")
    audio.resume("jamais-utilisé")
    audio.seek("jamais-utilisé", 5)


async def test_play_applies_starting_volume(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal", volume=0.5))
    await asyncio.sleep(0.01)
    assert audio._channels["principal"].playback.volume == 0.5

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_set_volume_changes_it_while_playing(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)
    assert audio._channels["principal"].playback.volume == 1.0

    audio.set_volume("principal", 0.3)
    assert audio._channels["principal"].playback.volume == 0.3

    audio.set_volume("principal", 5)  # clampé à 1.0
    assert audio._channels["principal"].playback.volume == 1.0

    audio.set_volume("principal", -1)  # clampé à 0.0
    assert audio._channels["principal"].playback.volume == 0.0

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def test_set_volume_on_inactive_channel_is_a_noop():
    audio._channels.clear()
    audio.set_volume("jamais-utilisé", 0.5)  # ne doit pas lever
    assert audio.status("jamais-utilisé") == "stopped"


async def test_loop_mark_start_then_mark_end_activates_the_loop(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer(samplerate=1000, total_frames=5000))
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    audio.seek("principal", 1.0)
    audio.loop_mark_start("principal")
    audio.seek("principal", 3.0)
    activated = audio.loop_mark_end("principal")

    pb = audio._channels["principal"].playback
    assert activated is True
    assert pb.loop_start == 1000
    assert pb.loop_end == 3000

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_position_en_secondes(monkeypatch):
    from packs.audio.api import AudioApi

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer(samplerate=1000, total_frames=5000))
    audio._channels.clear()
    assert AudioApi().position("principal") is None

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)
    audio.seek("principal", 2.5)
    assert AudioApi().position("principal") == 2.5

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert AudioApi().position("principal") is None


async def test_loop_mark_end_ignored_without_a_start_or_before_it(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer(samplerate=1000, total_frames=5000))
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    # Pas de début marqué du tout.
    assert audio.loop_mark_end("principal") is False

    # Fin avant (ou égale à) le début marqué : ignoré aussi.
    audio.seek("principal", 3.0)
    audio.loop_mark_start("principal")
    audio.seek("principal", 3.0)
    assert audio.loop_mark_end("principal") is False
    audio.seek("principal", 1.0)
    assert audio.loop_mark_end("principal") is False

    pb = audio._channels["principal"].playback
    assert pb.loop_end is None

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_loop_clear_and_marking_a_new_start_both_deactivate_the_loop(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer(samplerate=1000, total_frames=5000))
    audio._channels.clear()

    task = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    audio.loop_mark_start("principal")
    audio.seek("principal", 2.0)
    assert audio.loop_mark_end("principal") is True
    pb = audio._channels["principal"].playback
    assert pb.loop_end is not None

    audio.loop_clear("principal")
    assert pb.loop_start is None
    assert pb.loop_end is None

    # Reposer un début efface une fin déjà marquée (pas de boucle périmée).
    audio.seek("principal", 1.0)
    audio.loop_mark_start("principal")
    audio.seek("principal", 2.0)
    audio.loop_mark_end("principal")
    assert pb.loop_end is not None
    audio.loop_mark_start("principal")
    assert pb.loop_end is None

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def test_loop_functions_on_inactive_channel_are_noops():
    audio._channels.clear()
    audio.loop_mark_start("jamais-utilisé")
    assert audio.loop_mark_end("jamais-utilisé") is False
    audio.loop_clear("jamais-utilisé")


async def test_real_player_aborts_the_stream_when_cancelled(monkeypatch):
    # BUG-010 : annuler la tâche asyncio qui attend la fin de la lecture ne
    # coupe jamais le flux PortAudio réel tout seul — sans un arrêt explicite
    # et thread-safe (`.abort()`), le son continuait de jouer indéfiniment
    # malgré un `audio_stop`/une nouvelle lecture exclusive "réussie" côté
    # logique (signalé par François). Réécrit pour `sd.OutputStream` (BUG-021 :
    # l'ancienne API `sd.play()`/`wait()`/`stop()` est un singleton global
    # incompatible avec des lectures superposées — deux canaux se marchaient
    # dessus, cause du gel serveur). `sounddevice`/`soundfile` mockés ici (pas
    # de fichier ni de son réel), seul le comportement d'annulation est exercé.
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    calls: list[str] = []

    class _FakeStream:
        def __init__(self, **kwargs) -> None:
            pass

        def start(self) -> None:
            calls.append("start")

        def abort(self) -> None:
            calls.append("abort")

        def close(self) -> None:
            calls.append("close")

    monkeypatch.setattr(sf, "read", lambda path, **kwargs: (np.zeros((10, 1)), 44100))
    monkeypatch.setattr(sd, "OutputStream", lambda **kwargs: _FakeStream(**kwargs))

    player = audio._SoundDevicePlayer()
    task = asyncio.create_task(player.play("fake.wav"))
    await asyncio.sleep(0.05)  # laisse le stream démarrer (rien ne le termine tout seul ici)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)

    assert calls == ["start", "abort", "close"]
    assert task.cancelled()


async def test_real_player_starts_at_the_requested_position(monkeypatch):
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    class _FakeStream:
        def __init__(self, **kwargs) -> None:
            pass

        def start(self) -> None:
            pass

        def abort(self) -> None:
            pass

        def close(self) -> None:
            pass

    playback_holder: dict = {}
    monkeypatch.setattr(sf, "read", lambda path, **kwargs: (np.zeros((10, 1)), 1000))
    monkeypatch.setattr(sd, "OutputStream", lambda **kwargs: _FakeStream(**kwargs))

    player = audio._SoundDevicePlayer()
    task = asyncio.create_task(
        player.play("fake.wav", start_at=0.004, on_ready=lambda pb: playback_holder.setdefault("pb", pb))
    )
    await asyncio.sleep(0.01)

    assert playback_holder["pb"].position == 4  # 0.004s * 1000 Hz

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_real_player_loops_sample_accurately_within_one_callback(monkeypatch):
    # DEC-45 : un looper "à la Ableton" doit boucler DANS le même appel de
    # callback quand la boucle est plus courte que le buffer audio, sinon
    # décrochage audible à chaque tour — exercé directement sur le vrai
    # callback de _SoundDevicePlayer (jamais invoqué par les autres tests
    # "real_player", qui ne simulent que start/abort/close).
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    captured: dict = {}

    class _FakeStream:
        def __init__(self, **kwargs) -> None:
            captured["callback"] = kwargs["callback"]

        def start(self) -> None:
            pass

        def abort(self) -> None:
            pass

        def close(self) -> None:
            pass

    data = (np.arange(10, dtype="float32") / 10).reshape(10, 1)  # valeurs 0.0..0.9
    monkeypatch.setattr(sf, "read", lambda path, **kwargs: (data, 1000))
    monkeypatch.setattr(sd, "OutputStream", lambda **kwargs: _FakeStream(**kwargs))

    playback_holder: dict = {}
    player = audio._SoundDevicePlayer()
    task = asyncio.create_task(
        player.play("fake.wav", on_ready=lambda pb: playback_holder.setdefault("pb", pb))
    )
    await asyncio.sleep(0.01)

    pb = playback_holder["pb"]
    pb.position = 2
    pb.loop_start = 2
    pb.loop_end = 5  # boucle de 3 frames (indices 2, 3, 4)

    outdata = np.zeros((7, 1), dtype="float32")
    captured["callback"](outdata, 7, None, None)

    expected = np.array([0.2, 0.3, 0.4, 0.2, 0.3, 0.4, 0.2], dtype="float32").reshape(7, 1)
    np.testing.assert_allclose(outdata, expected, atol=1e-6)
    assert pb.position == 3  # 2 tours complets + 1 frame du 3e

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_real_player_broadcasts_progress_when_given_a_widget_id(monkeypatch):
    # WIDGET-METER-01/WIDGET-AUDIOPLAYER-01 : la position/le niveau réels sont
    # diffusés sur /ws pour le widget lié, pas seulement pour un canal audio.
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    broadcasts: list[dict] = []

    async def fake_broadcast(message):
        broadcasts.append(message)

    monkeypatch.setattr("live.broadcast", fake_broadcast)

    class _FakeStream:
        def __init__(self, **kwargs) -> None:
            self._finished_callback = kwargs["finished_callback"]

        def start(self) -> None:
            pass

        def abort(self) -> None:
            pass

        def close(self) -> None:
            pass

        def finish_now(self) -> None:
            self._finished_callback()

    streams: list[_FakeStream] = []

    def make_stream(**kwargs):
        stream = _FakeStream(**kwargs)
        streams.append(stream)
        return stream

    monkeypatch.setattr(sf, "read", lambda path, **kwargs: (np.ones((10, 1)) * 0.5, 44100))
    monkeypatch.setattr(sd, "OutputStream", make_stream)
    monkeypatch.setattr(audio, "_PROGRESS_INTERVAL_SECONDS", 0.01)

    player = audio._SoundDevicePlayer()
    task = asyncio.create_task(player.play("fake.wav", widget_id=42))
    await asyncio.sleep(0.05)  # laisse au moins un cycle de progression s'exécuter
    streams[0].finish_now()
    await asyncio.wait_for(task, timeout=1)

    assert any(b["type"] == "audio_progress" and b["widget_id"] == 42 for b in broadcasts)
    # Dernier message : signal de fin (finished=True) pour que le widget efface
    # sa barre de progression au lieu de rester figé sur la dernière valeur.
    assert broadcasts[-1] == {
        "type": "audio_progress",
        "widget_id": 42,
        "channel": "principal",
        "file": "fake.wav",
        "elapsed": 0.0,
        "duration": 0.0,
        "level": 0.0,
        "bands": [],
        "finished": True,
    }


async def test_load_decodes_once_then_serves_from_cache(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    sf.write(tmp_path / "boom.wav", np.zeros((100, 2), dtype="float32"), 8000)
    decodes: list[str] = []
    real_decode = audio._decode
    monkeypatch.setattr(audio, "_decode", lambda path: decodes.append(path) or real_decode(path))

    await audio.preload("boom.wav")
    data, samplerate = await audio.load("boom.wav")

    assert len(decodes) == 1
    assert data.dtype == "float32" and data.shape == (100, 2) and samplerate == 8000

    sf.write(tmp_path / "boom.wav", np.zeros((50, 2), dtype="float32"), 8000)  # fichier modifié
    import os

    os.utime(tmp_path / "boom.wav", ns=(1, 1))  # mtime différent quelle que soit la précision du FS
    data, _ = await audio.load("boom.wav")
    assert len(decodes) == 2 and data.shape == (50, 2)


async def test_cache_evicts_oldest_beyond_budget(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(audio, "AUDIO_CACHE_BYTES", 1500)  # ~1 fichier de 1000 octets, pas 2
    for name in ("a.wav", "b.wav"):
        sf.write(tmp_path / name, np.zeros((250, 1), dtype="float32"), 8000)  # 1000 octets décodés

    await audio.preload("a.wav")
    await audio.preload("b.wav")

    assert list(audio._cache) == [str(tmp_path / "b.wav")]


async def test_stop_all_cancels_every_channel(monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer(duration=5))
    audio._channels.clear()
    tasks = [
        asyncio.create_task(audio.play("a.mp3", channel="un")),
        asyncio.create_task(audio.play("b.mp3", channel="deux")),
    ]
    await asyncio.sleep(0.01)

    audio.stop_all()
    await asyncio.gather(*tasks, return_exceptions=True)

    assert all(t.cancelled() for t in tasks)


async def test_fade_out_lowers_volume_then_stops(monkeypatch):
    from packs.audio.api import AudioApi

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    play = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    fade = asyncio.create_task(AudioApi().fade_out("principal", 0.4))
    seen: list[float] = []
    while not fade.done():
        pb = audio.playback_of("principal")
        if pb is not None:
            seen.append(pb.volume)
        await asyncio.sleep(0.03)
    await asyncio.gather(play, return_exceptions=True)

    assert seen == sorted(seen, reverse=True) and seen[0] > seen[-1]  # descend, sans à-coup
    assert audio.status("principal") == "stopped"


async def test_fade_out_leaves_a_sound_started_meanwhile_alone(monkeypatch):
    from packs.audio.api import AudioApi

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    old = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)

    fade = asyncio.create_task(AudioApi().fade_out("principal", 0.5))
    await asyncio.sleep(0.1)
    new = asyncio.create_task(audio.play("b.mp3", channel="principal"))  # exclusif : remplace l'ancien
    await asyncio.sleep(0.02)
    await fade

    assert audio.status("principal") == "playing"  # le nouveau son n'a été ni baissé ni coupé
    assert audio.playback_of("principal").volume == 1.0
    new.cancel()
    await asyncio.gather(old, new, return_exceptions=True)


async def test_fade_volume_glides_to_target_and_keeps_playing(monkeypatch):
    from packs.audio.api import AudioApi

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    play = asyncio.create_task(audio.play("a.mp3", channel="principal", volume=1.0))
    await asyncio.sleep(0.01)

    fade = asyncio.create_task(AudioApi().fade_volume("principal", 0.25, 0.4))
    seen: list[float] = []
    while not fade.done():
        seen.append(audio.playback_of("principal").volume)
        await asyncio.sleep(0.03)

    assert await fade is True
    assert seen == sorted(seen, reverse=True) and seen[0] > 0.25
    assert audio.playback_of("principal").volume == 0.25  # valeur finale exacte
    assert audio.status("principal") == "playing"  # contrairement à fade_out, le son continue
    play.cancel()
    await asyncio.gather(play, return_exceptions=True)


async def test_direct_volume_change_takes_over_a_running_fade(monkeypatch):
    from packs.audio.api import AudioApi

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    play = asyncio.create_task(audio.play("a.mp3", channel="principal", volume=1.0))
    await asyncio.sleep(0.01)
    api = AudioApi()

    fade = asyncio.create_task(api.fade_volume("principal", 0.0, 1.0))
    await asyncio.sleep(0.15)
    api.set_volume("principal", 0.8)  # réglage direct (fader) : reprend la main
    await asyncio.gather(fade, return_exceptions=True)
    await asyncio.sleep(0.15)

    assert fade.cancelled()
    assert audio.playback_of("principal").volume == 0.8  # l'ancien fondu n'a pas continué de le baisser
    play.cancel()
    await asyncio.gather(play, return_exceptions=True)


def test_led_state_couleurs(monkeypatch):
    """Lecture -> rouge, pause -> orange, repos -> `style.color` du pad (noir sans couleur)."""
    import db
    import extensions
    from models import Widget, View
    from packs.audio import engine as audio
    from sqlalchemy.pool import StaticPool
    from sqlmodel import Session, SQLModel, create_engine

    memory = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(memory)
    monkeypatch.setattr(db, "engine", memory)  # jamais la vraie base

    sent = []
    monkeypatch.setattr(extensions, "led_set", lambda session, wid, rgb: sent.append(rgb))
    with Session(memory) as s:
        view = View(name="v")
        s.add(view)
        s.commit()
        w = Widget(view_id=view.id, kind="pad", style={"color": "#0000ff"})
        s.add(w)
        s.commit()
        wid = w.id
    audio._led_state(wid, "playing")
    audio._led_state(wid, "paused")
    audio._led_state(wid, "rest")
    audio._led_state(999999, "rest")
    assert sent == [(239, 68, 68), (245, 158, 11), (0, 0, 255), (0, 0, 0)]
