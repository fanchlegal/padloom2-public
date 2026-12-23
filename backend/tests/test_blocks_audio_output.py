import asyncio
import time

from blocks import run_flow
from packs.audio import engine as audio


class _FakePlayer:
    async def play(
        self,
        file_path: str,
        widget_id: int | None = None,
        channel: str = "principal",
        start_at: float = 0.0,
        volume: float = 1.0,
        on_ready=None,
    ) -> None:
        if on_ready is not None:
            # Assez réaliste pour exercer status()/pause()/resume()/seek()/loop
            # (cf. audio_toggle/audio_seek/audio_loop_*) sans jamais toucher
            # sounddevice/soundfile.
            pb = audio._PlaybackState(samplerate=1000, total_frames=1000)
            pb.position = int(start_at * pb.samplerate)
            pb.volume = volume
            on_ready(pb)
        # Une pause du ramasse-miettes dure jusqu'à 30 ms : plus court, le son était parfois fini
        # avant l'appui suivant du test (BUG-078).
        await asyncio.sleep(0.1)


def _graph_with_start_and_end_branches(data: dict) -> dict:
    return {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a1", "type": "audio_output", "data": data},
            {"id": "s_start", "type": "script", "data": {"code": "ctx.setdefault('order', []).append('start')"}},
            {"id": "s_end", "type": "script", "data": {"code": "ctx.setdefault('order', []).append('end')"}},
        ],
        "edges": [
            {"id": "e1", "source": "t1", "target": "a1"},
            {"id": "e2", "source": "a1", "target": "s_start", "sourceHandle": "on_start"},
            {"id": "e3", "source": "a1", "target": "s_end", "sourceHandle": "on_end"},
        ],
    }


async def test_audio_output_fires_on_start_before_on_end(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _graph_with_start_and_end_branches({"file": "cue.mp3"})
    log = await run_flow(graph, {}, db_session)

    assert log.context["order"] == ["start", "end"]


async def test_audio_output_reports_error_without_crashing_flow(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _graph_with_start_and_end_branches({"file": ""})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "audio_error" in log.context
    # Aucune branche on_start/on_end ne doit se déclencher si le fichier manque.
    assert "order" not in log.context


async def test_on_start_branch_does_not_block_playback(db_session, monkeypatch):
    # Régression : un premier essai de l'implémentation attendait la branche
    # "on_start" (delay compris) avant même de démarrer la lecture — ce qui
    # aurait retardé le son lui-même au lieu de le laisser jouer en parallèle.
    monkeypatch.setattr(audio, "_player", _FakePlayer())  # lecture factice de 0.02s
    audio._channels.clear()

    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a1", "type": "audio_output", "data": {"file": "cue.mp3"}},
            {"id": "d1", "type": "delay", "data": {"seconds": 0.1}},  # plus long que la lecture
            {"id": "s_delayed", "type": "script", "data": {"code": "ctx['delayed_ran'] = True"}},
            {"id": "s_end", "type": "script", "data": {"code": "ctx['end_ran'] = True"}},
        ],
        "edges": [
            {"id": "e1", "source": "t1", "target": "a1"},
            {"id": "e2", "source": "a1", "target": "d1", "sourceHandle": "on_start"},
            {"id": "e3", "source": "d1", "target": "s_delayed"},
            {"id": "e4", "source": "a1", "target": "s_end", "sourceHandle": "on_end"},
        ],
    }

    start = time.monotonic()
    log = await run_flow(graph, {}, db_session)
    elapsed = time.monotonic() - start

    assert log.context["end_ran"] is True
    assert log.context["delayed_ran"] is True
    # Les deux branches tournent en parallèle (~0.1s, la plus longue) plutôt que
    # l'une après l'autre (0.02 + 0.1 = 0.12s minimum en séquentiel).
    assert elapsed < 0.13


async def test_second_trigger_on_same_channel_cancels_first_pending_cue(db_session, monkeypatch):
    # Le cas DEC-05 : un premier pad lance un son + une cue lumière à 0.3s ; un
    # second pad relance le même canal (exclusif) avant que la cue ne parte —
    # la cue du premier ne doit jamais se déclencher, et le premier trigger doit
    # quand même se terminer normalement (pas d'exception qui remonte).
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    first_graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a1", "type": "audio_output", "data": {"file": "first.mp3", "channel": "principal"}},
            {"id": "d1", "type": "delay", "data": {"seconds": 0.3}},
            {"id": "s1", "type": "script", "data": {"code": "ctx['first_cue_fired'] = True"}},
        ],
        "edges": [
            {"id": "e1", "source": "t1", "target": "a1"},
            {"id": "e2", "source": "a1", "target": "d1", "sourceHandle": "on_start"},
            {"id": "e3", "source": "d1", "target": "s1"},
        ],
    }
    second_graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a2", "type": "audio_output", "data": {"file": "second.mp3", "channel": "principal"}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "a2"}],
    }

    first_run = asyncio.ensure_future(run_flow(first_graph, {}, db_session))
    await asyncio.sleep(0.005)  # laisser le premier son + sa cue en attente démarrer
    second_log = await run_flow(second_graph, {}, db_session)
    first_log = await first_run

    assert second_log.steps[0].handle == "on_end"
    assert "first_cue_fired" not in first_log.context
    assert any(step.error == "annulé" for step in first_log.steps)


async def test_audio_stop_cancels_pending_cue_on_explicit_stop(db_session, monkeypatch):
    # Le cas visé par CAHIER_DES_CHARGES.md Phase 2 : un pad lance un son + une
    # cue lumière à 0.3s ; un second pad appelle explicitement `audio_stop` sur ce
    # canal avant que la cue ne parte — elle ne doit jamais se déclencher, et le
    # premier trigger doit se terminer sans exception qui remonte.
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    first_graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a1", "type": "audio_output", "data": {"file": "first.mp3", "channel": "principal"}},
            {"id": "d1", "type": "delay", "data": {"seconds": 0.3}},
            {"id": "s1", "type": "script", "data": {"code": "ctx['cue_fired'] = True"}},
        ],
        "edges": [
            {"id": "e1", "source": "t1", "target": "a1"},
            {"id": "e2", "source": "a1", "target": "d1", "sourceHandle": "on_start"},
            {"id": "e3", "source": "d1", "target": "s1"},
        ],
    }
    stop_graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "x1", "type": "audio_stop", "data": {"channel": "principal"}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }

    first_run = asyncio.ensure_future(run_flow(first_graph, {}, db_session))
    await asyncio.sleep(0.005)  # laisser le son + sa cue en attente démarrer
    stop_log = await run_flow(stop_graph, {}, db_session)
    first_log = await first_run

    assert stop_log.steps[0].handle == "default"
    assert "cue_fired" not in first_log.context
    assert any(step.error == "annulé" for step in first_log.steps)


def _toggle_graph(data: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "x1", "type": "audio_toggle", "data": data}],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }


async def test_audio_toggle_starts_playback_on_first_press(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    log = await run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)

    assert log.steps[0].handle == "on_end"


async def test_audio_toggle_pauses_a_running_playback_then_resumes_it(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _toggle_graph({"file": "cue.mp3", "channel": "principal"})
    first_run = asyncio.ensure_future(run_flow(graph, {}, db_session))
    await asyncio.sleep(0.005)  # laisser la lecture démarrer réellement (channel actif)

    pause_log = await run_flow(graph, {}, db_session)
    assert pause_log.steps[0].handle == "paused"
    assert audio.status("principal") == "paused"

    resume_log = await run_flow(graph, {}, db_session)
    assert resume_log.steps[0].handle == "resumed"
    assert audio.status("principal") == "playing"

    await first_run  # laisse la lecture d'origine se terminer normalement


async def test_audio_toggle_reports_error_without_a_file_when_stopped(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    log = await run_flow(_toggle_graph({"channel": "principal"}), {}, db_session)

    assert log.steps[0].handle == "error"
    assert "audio_error" in log.context


async def test_audio_output_start_at_seeks_before_first_playback(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _graph_with_start_and_end_branches({"file": "cue.mp3", "start_at": 0.3})
    run_task = asyncio.ensure_future(run_flow(graph, {}, db_session))
    await asyncio.sleep(0.005)  # laisser la lecture démarrer réellement

    assert audio._channels["principal"].playback.position == 300  # 0.3s * 1000Hz (fake samplerate)

    await run_task


def _seek_graph(data: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "x1", "type": "audio_seek", "data": data}],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }


def _loop_graph(kind: str, data: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "x1", "type": kind, "data": data}],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }


def _volume_graph(data: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "x1", "type": "audio_set_volume", "data": data}],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }


async def test_audio_seek_repositions_a_running_playback(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)
    )
    await asyncio.sleep(0.005)

    log = await run_flow(_seek_graph({"channel": "principal", "seconds": 0.5}), {}, db_session)

    assert log.steps[0].handle == "default"
    assert audio._channels["principal"].playback.position == 500

    await play_run


async def test_audio_output_volume_field_is_applied_at_start(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(
            _graph_with_start_and_end_branches({"file": "cue.mp3", "channel": "principal", "volume": 40}),
            {},
            db_session,
        )
    )
    await asyncio.sleep(0.005)

    assert audio._channels["principal"].playback.volume == 0.4

    await play_run


async def test_audio_set_volume_changes_a_running_playback(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)
    )
    await asyncio.sleep(0.005)

    log = await run_flow(_volume_graph({"channel": "principal", "volume": 25}), {}, db_session)

    assert log.steps[0].handle == "default"
    assert audio._channels["principal"].playback.volume == 0.25

    await play_run


async def test_audio_set_volume_source_v_reads_trigger_context(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)
    )
    await asyncio.sleep(0.005)

    await run_flow(_volume_graph({"channel": "principal", "source": "v"}), {"v": 0.6}, db_session)
    assert audio._channels["principal"].playback.volume == 0.6

    await run_flow(_volume_graph({"channel": "principal", "source": "v"}), {"v": 5}, db_session)  # clampé
    assert audio._channels["principal"].playback.volume == 1.0

    await run_flow(_volume_graph({"channel": "principal", "source": "v"}), {}, db_session)  # absent -> 0
    assert audio._channels["principal"].playback.volume == 0.0

    await play_run


async def test_audio_loop_mark_start_and_end_activate_a_loop_then_clear_disables_it(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)
    )
    await asyncio.sleep(0.005)

    await run_flow(_seek_graph({"channel": "principal", "seconds": 0.1}), {}, db_session)
    await run_flow(_loop_graph("audio_loop_mark_start", {"channel": "principal"}), {}, db_session)
    await run_flow(_seek_graph({"channel": "principal", "seconds": 0.5}), {}, db_session)
    log = await run_flow(_loop_graph("audio_loop_mark_end", {"channel": "principal"}), {}, db_session)

    assert log.steps[0].handle == "activated"
    pb = audio._channels["principal"].playback
    assert pb.loop_start == 100
    assert pb.loop_end == 500

    clear_log = await run_flow(_loop_graph("audio_loop_clear", {"channel": "principal"}), {}, db_session)

    assert clear_log.steps[0].handle == "default"
    assert pb.loop_start is None
    assert pb.loop_end is None

    await play_run


async def test_audio_loop_mark_end_ignored_without_a_prior_start(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    play_run = asyncio.ensure_future(
        run_flow(_toggle_graph({"file": "cue.mp3", "channel": "principal"}), {}, db_session)
    )
    await asyncio.sleep(0.005)

    log = await run_flow(_loop_graph("audio_loop_mark_end", {"channel": "principal"}), {}, db_session)

    assert log.steps[0].handle == "ignored"

    await play_run


def _bank_graph(data: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "x1", "type": "audio_bank_play", "data": data}],
        "edges": [{"id": "e1", "source": "t1", "target": "x1"}],
    }


async def test_audio_bank_play_starts_on_first_press(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _bank_graph({"file": "song1.mp3", "channel": "bank"})
    log = await run_flow(graph, {"widget_id": 1}, db_session)

    assert log.steps[0].handle == "on_end"


async def test_audio_bank_play_same_pad_pauses_then_resumes(db_session, monkeypatch):
    # Régression AUDIO-BANK-01 : le même pad (même widget_id) bascule pause/reprise sur SA
    # propre lecture, contrairement à audio_toggle qui ne distingue que le canal.
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph = _bank_graph({"file": "song1.mp3", "channel": "bank"})
    first_run = asyncio.ensure_future(run_flow(graph, {"widget_id": 1}, db_session))
    await asyncio.sleep(0.005)  # laisser la lecture démarrer réellement (channel actif)

    pause_log = await run_flow(graph, {"widget_id": 1}, db_session)
    assert pause_log.steps[0].handle == "paused"
    assert audio.status("bank") == "paused"

    resume_log = await run_flow(graph, {"widget_id": 1}, db_session)
    assert resume_log.steps[0].handle == "resumed"
    assert audio.status("bank") == "playing"

    await first_run


async def test_audio_bank_play_another_pad_cuts_and_restarts_at_zero(db_session, monkeypatch):
    # Régression AUDIO-BANK-01 : un AUTRE pad (widget_id différent) coupe la lecture en cours
    # et redémarre sa propre chanson à 0, même si le premier pad était en pause.
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    graph1 = _bank_graph({"file": "song1.mp3", "channel": "bank"})
    first_run = asyncio.ensure_future(run_flow(graph1, {"widget_id": 1}, db_session))
    await asyncio.sleep(0.005)

    graph2 = _bank_graph({"file": "song2.mp3", "channel": "bank"})
    second_run = asyncio.ensure_future(run_flow(graph2, {"widget_id": 2}, db_session))
    await asyncio.sleep(0.005)
    assert audio.current_widget("bank") == 2

    log = await second_run
    assert log.steps[0].handle == "on_end"
    await first_run  # la lecture du pad 1 a été annulée par l'exclusivité du canal


async def test_audio_bank_play_reports_error_without_a_file_when_stopped(db_session, monkeypatch):
    monkeypatch.setattr(audio, "_player", _FakePlayer())
    audio._channels.clear()

    log = await run_flow(_bank_graph({"channel": "bank"}), {"widget_id": 1}, db_session)

    assert log.steps[0].handle == "error"
    assert "audio_error" in log.context


async def test_the_chosen_sound_wins_over_the_starting_file(db_session, monkeypatch):
    """*Lecture du son choisi* : `file` vient de la liste, sinon du réglage du bloc."""
    joues = []

    class _Player(_FakePlayer):
        async def play(self, file_path: str, **options) -> None:
            joues.append(file_path)
            await super().play(file_path, **options)

    monkeypatch.setattr(audio, "_player", _Player())
    audio._channels.clear()
    graph = _graph_with_start_and_end_branches({"file": "depart.flac"})
    graph["nodes"][1]["type"] = "audio_play_chosen"

    for ctx in ({}, {"file": "touche.flac"}):
        assert (await run_flow(graph, ctx, db_session)).context["order"] == ["start", "end"]
    assert joues == ["depart.flac", "touche.flac"]

    graph["nodes"][1]["data"] = {}
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "error" and "order" not in log.context
