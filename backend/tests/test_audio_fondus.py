"""Lancer un son en fondu, enchaîner deux sons (FONDU-01) : le vrai lecteur et son vrai callback, sur une
fausse carte son qu'on fait avancer à la main — rien ne sort des enceintes, et le temps des fondus ne
dépend pas de la vitesse de la machine."""

import asyncio

import numpy as np
import pytest
import sounddevice as sd
import soundfile as sf

import extensions
import live
from blocks import pl as pl_module
from blocks.engine import run_flow
from packs.audio import engine as audio, pads
from packs.audio.api import AudioApi

RATE = 1000
# Chaque fichier est un son constant : sa hauteur dit à la sortie qui joue, et à quel volume.
LEVELS = {"a.wav": 0.5, "b.wav": 0.1, "c.wav": 0.02, "court.wav": 0.1}


class _Card:
    def __init__(self) -> None:
        self.streams: list = []

    def open(self, **kwargs) -> "_Stream":
        return _Stream(self, **kwargs)

    async def play(self, seconds: float) -> float:
        """Fait avancer tous les sons d'autant ; renvoie ce qui sort à la fin."""
        out = 0.0
        for _ in range(round(seconds * 100)):  # blocs de 10 ms
            out = sum(stream.pull(RATE // 100) for stream in list(self.streams))
        await _settle()
        return out


class _Stream:
    def __init__(self, card, callback, finished_callback, **_kwargs) -> None:
        self.card, self.callback, self.finished = card, callback, finished_callback
        self.tape: list = []  # tout ce qui est sorti, échantillon par échantillon
        card.last = self

    def start(self) -> None:
        self.card.streams.append(self)

    def pull(self, frames: int) -> float:
        out = np.zeros((frames, 1), dtype="float32")
        try:
            self.callback(out, frames, None, None)
        except sd.CallbackStop:
            self.card.streams.remove(self)
            self.finished()
        self.tape.extend(out[:, 0].tolist())
        return float(out[-1, 0])

    def abort(self) -> None:
        if self in self.card.streams:
            self.card.streams.remove(self)

    def close(self) -> None:
        self.abort()


async def _settle() -> None:
    await asyncio.sleep(0.02)  # le décodage passe par un fil


@pytest.fixture
def card(monkeypatch):
    card = _Card()

    def read(path, **_kwargs):
        name = path.rsplit("/", 1)[-1]
        if name not in LEVELS:
            raise RuntimeError("fichier illisible")
        frames = RATE // 2 if name == "court.wav" else RATE * 100
        return np.full((frames, 1), LEVELS[name], dtype="float32"), RATE

    monkeypatch.setattr(sf, "read", read)
    monkeypatch.setattr(sd, "OutputStream", card.open)
    audio._channels.clear()
    audio._cache.clear()
    yield card
    audio._channels.clear()
    audio._cache.clear()


def _flow(*nodes: tuple[str, str, dict], edges: tuple = ()) -> dict:
    """`edges` : (source, sortie, cible). Le premier bloc est branché au déclencheur."""
    return {
        "nodes": [{"id": "t", "type": "trigger", "data": {}}]
        + [{"id": i, "type": kind, "data": data} for i, kind, data in nodes],
        "edges": [{"source": "t", "target": nodes[0][0]}]
        + [{"source": s, "sourceHandle": h, "target": t} for s, h, t in edges],
    }


@pytest.fixture
def press(db_session):
    """Appuie sur un pad qui porte ce bloc (ou ce flow) ; renvoie la tâche du flow."""
    tasks = []

    async def _press(kind_or_flow, config: dict | None = None, widget_id: int | None = None) -> asyncio.Task:
        graph = kind_or_flow if config is None else _flow(("b", kind_or_flow, config))
        tasks.append(asyncio.create_task(run_flow(graph, {"widget_id": widget_id}, db_session)))
        await _settle()
        return tasks[-1]

    yield _press
    for task in tasks:
        task.cancel()


def _steps(task: asyncio.Task) -> dict:
    assert task.done(), "le flow est resté bloqué"
    return {step.node_id: step.handle or step.error for step in task.result().steps}


async def test_fade_in_reaches_the_volume_of_the_block(card, press):
    task = await press("audio_fade_in", {"file": "a.wav", "fade": 2, "volume": 60})
    assert await card.play(0.01) < 0.01  # part du silence
    middle = await card.play(1)
    assert 0 < middle < 0.3
    assert await card.play(1.1) == pytest.approx(0.5 * 0.6)
    assert not task.done()  # le bloc attend la fin du son, comme Lecture audio
    await card.play(100)
    assert _steps(task) == {"b": "on_end"}


async def test_fade_in_cuts_what_was_playing_on_the_group(card, press):
    first = await press("audio_output", {"file": "a.wav"})
    await press("audio_fade_in", {"file": "b.wav", "fade": 1})
    assert len(card.streams) == 1
    assert _steps(first) == {"b": "annulé"}


async def test_zero_seconds_starts_at_full_volume(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 0, "volume": 50})
    assert await card.play(0.01) == pytest.approx(0.05)
    assert len(card.streams) == 1


async def test_crossfade_plays_both_then_only_the_new_one(card, press):
    first = await press("audio_output", {"file": "a.wav", "volume": 80})
    assert await card.play(1) == pytest.approx(0.4)
    await press("audio_crossfade", {"file": "b.wav", "fade": 2, "volume": 50})
    assert await card.play(0.01) == pytest.approx(0.4, abs=0.01)  # pas de saut au départ
    assert await card.play(0.99) == pytest.approx((0.4 + 0.05) * 0.7071, abs=0.005)  # les deux, à -3 dB
    assert len(card.streams) == 2 and not first.done()
    assert await card.play(1.1) == pytest.approx(0.05)
    assert len(card.streams) == 1
    assert _steps(first) == {"b": "annulé"}


async def test_crossfade_on_a_silent_group_just_fades_in(card, press):
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    assert 0 < await card.play(0.5) < 0.1
    assert await card.play(0.6) == pytest.approx(0.1)


async def test_the_replaced_sound_does_not_start_what_follows_it(card, press):
    # Sinon la suite du premier son couperait le nouveau à la fin du fondu.
    first = await press(
        _flow(
            ("a", "audio_output", {"file": "a.wav"}),
            ("suite", "audio_fade_in", {"file": "c.wav"}),
            edges=(("a", "on_end", "suite"),),
        )
    )
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    assert await card.play(3) == pytest.approx(0.1)
    assert _steps(first) == {"a": "annulé"}


@pytest.mark.parametrize("how", ["stop", "panic", "exclusive"])
async def test_nothing_survives_an_interruption(card, press, how, db_session):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 2})
    await card.play(1)
    if how == "exclusive":
        await press("audio_output", {"file": "c.wav", "volume": 100})
        assert await card.play(3) == pytest.approx(0.02)  # celui-là, seul, à son volume
    else:
        await press("panic" if how == "panic" else "audio_stop", {})
        assert card.streams == []
        assert await card.play(3) == 0
        assert audio.status("principal") == "stopped"


async def test_stop_after_the_new_sound_ended_still_cuts_the_old_one(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "court.wav", "fade": 5})
    await card.play(1)
    assert len(card.streams) == 1  # le nouveau, plus court que le fondu, est fini
    await press("audio_stop", {})
    assert card.streams == []


async def test_stop_or_panic_during_decoding_starts_nothing(card, press, monkeypatch):
    ready = asyncio.Event()
    load = audio.load

    async def slow_load(path):
        if path == "b.wav":
            await ready.wait()
        return await load(path)

    monkeypatch.setattr(audio, "load", slow_load)
    for stop in ("audio_stop", "panic"):
        ready.clear()
        await press("audio_output", {"file": "a.wav"})
        await press("audio_crossfade", {"file": "b.wav", "fade": 1})
        assert await card.play(0.1) == pytest.approx(0.5)  # pas de trou en attendant
        await press(stop, {})
        ready.set()
        await _settle()
        assert card.streams == []


async def test_fading_stop_takes_the_leaving_sound_with_it(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 20})
    await card.play(1)
    stopping = await press("audio_stop", {"fade": 0.2})
    assert await card.play(0.25) < 0.1  # le son qui partait en 20 s est parti lui aussi
    await asyncio.wait_for(stopping, 2)
    await _settle()
    assert card.streams == []


async def test_crossfade_takes_over_a_fading_stop(card, press):
    await press("audio_output", {"file": "a.wav"})
    stopping = await press("audio_stop", {"fade": 0.3})
    await asyncio.sleep(0.1)
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    await asyncio.wait_for(stopping, 2)
    assert await card.play(1.1) == pytest.approx(0.1)  # l'arrêt visait le premier son, pas celui-ci


async def test_repeated_presses_end_with_one_sound(card, press):
    await press("audio_output", {"file": "a.wav"})
    for file in ("b.wav", "b.wav", "c.wav", "b.wav"):
        await press("audio_crossfade", {"file": file, "fade": 2, "volume": 50})
        await card.play(0.3)
    assert len(card.streams) == 5
    assert await card.play(2.1) == pytest.approx(0.05)
    assert len(card.streams) == 1
    state = audio._channels["principal"]
    assert not state.leaving and not state.loading


async def test_two_presses_during_decoding_play_only_the_last(card, press, monkeypatch):
    ready = asyncio.Event()
    load = audio.load

    async def slow_load(path):
        await ready.wait()
        return await load(path)

    monkeypatch.setattr(audio, "load", slow_load)
    await press("audio_crossfade", {"file": "a.wav", "fade": 1})
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    ready.set()
    await _settle()
    assert len(card.streams) == 1
    assert await card.play(1.1) == pytest.approx(0.1)


async def test_volume_set_during_the_fade_is_the_one_reached(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 1, "volume": 100})
    await card.play(0.5)
    await press("audio_set_volume", {"volume": 30})
    assert await card.play(0.6) == pytest.approx(0.03)

    await press("audio_crossfade", {"file": "a.wav", "fade": 1})
    await card.play(0.5)
    await press("audio_set_volume", {"volume": 0})
    assert await card.play(0.1) == 0  # à zéro, on n'entend plus rien du groupe, son sortant compris


async def test_a_sliding_volume_and_the_fade_add_up(card, press):
    await press("audio_fade_in", {"file": "a.wav", "fade": 1})
    await press("audio_set_volume", {"volume": 40, "fade": 0.2})
    await asyncio.sleep(0.3)
    assert await card.play(1.1) == pytest.approx(0.2)


async def test_pause_freezes_both_sounds_and_resume_finishes_the_fade(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    await card.play(0.5)
    audio.pause("principal")
    assert await card.play(5) == 0
    audio.resume("principal")
    assert await card.play(0.6) == pytest.approx(0.1)
    assert len(card.streams) == 1


async def test_crossfade_from_a_paused_group_leaves_no_frozen_sound(card, press):
    await press("audio_output", {"file": "a.wav"})
    await press("audio_crossfade", {"file": "b.wav", "fade": 5})
    audio.pause("principal")
    await press("audio_crossfade", {"file": "c.wav", "fade": 1})
    assert len(card.streams) == 1
    assert await card.play(1.1) == pytest.approx(0.02)


async def test_unreadable_file_leaves_the_current_sound_alone(card, press):
    await press("audio_output", {"file": "a.wav", "volume": 80})
    for config in ({"file": "absent.wav"}, {"file": ""}):
        for kind in ("audio_crossfade", "audio_fade_in"):
            assert _steps(await press(kind, config)) == {"b": "error"}
    assert await card.play(1) == pytest.approx(0.4)


@pytest.mark.parametrize("kind", ["audio_fade_in", "audio_crossfade"])
@pytest.mark.parametrize("first", ["audio_output", "audio_fade_in", "audio_crossfade"])
async def test_chaining_after_the_end_of_a_sound(card, press, first, kind):
    # Le second bloc tourne DANS la tâche du premier : l'annuler l'annulerait lui-même (BUG-097).
    task = await press(
        _flow(("a", first, {"file": "court.wav"}), ("b", kind, {"file": "a.wav", "fade": 1}), edges=(("a", "on_end", "b"),))
    )
    await card.play(0.6)
    assert await card.play(1.1) == pytest.approx(0.5)
    await card.play(100)
    assert _steps(task) == {"a": "on_end", "b": "on_end"}


@pytest.mark.parametrize("kind", ["audio_fade_in", "audio_crossfade"])
async def test_chaining_a_while_after_the_start_of_a_sound(card, press, kind):
    # Son -> on_start -> délai -> l'autre son, trois fois de suite : le bloc fait partie des cues que
    # son propre lancement annule.
    task = await press(
        _flow(
            ("a", "audio_output", {"file": "a.wav"}),
            ("d", "delay", {"seconds": 0.05}),
            ("b", kind, {"file": "b.wav", "fade": 1}),
            ("d2", "delay", {"seconds": 0.05}),
            ("c", kind, {"file": "c.wav", "fade": 1}),
            edges=(("a", "on_start", "d"), ("d", "default", "b"), ("b", "on_start", "d2"), ("d2", "default", "c")),
        )
    )
    await asyncio.sleep(0.25)
    assert await card.play(1.1) == pytest.approx(0.02)
    assert len(card.streams) == 1
    await press("audio_stop", {})
    assert card.streams == []
    await asyncio.wait_for(task, 1)


async def test_pending_cues_of_the_replaced_sound_are_cancelled(card, press):
    first = await press(
        _flow(
            ("a", "audio_output", {"file": "a.wav"}),
            ("d", "delay", {"seconds": 0.2}),
            ("cue", "toggle_state", {}),
            edges=(("a", "on_start", "d"), ("d", "default", "cue")),
        )
    )
    await press("audio_crossfade", {"file": "b.wav", "fade": 1})
    await card.play(1.1)
    await asyncio.sleep(0.25)
    assert "cue" not in _steps(first)
    assert not pl_module._pending_waits


async def test_screens_follow_the_new_sound_even_from_the_same_pad(card, press, monkeypatch):
    sent: list[tuple] = []

    async def broadcast(message):
        sent.append((message["widget_id"], message["file"], bool(message.get("finished"))))

    monkeypatch.setattr(live, "broadcast", broadcast)
    monkeypatch.setattr(audio, "_led_state", lambda widget_id, state: sent.append(("led", state)))
    monkeypatch.setattr(pads, "push", lambda *a, **k: None)
    await press("audio_crossfade", {"file": "a.wav", "fade": 1}, widget_id=7)
    await asyncio.sleep(0.1)
    sent.clear()
    await press("audio_crossfade", {"file": "b.wav", "fade": 1}, widget_id=7)
    await asyncio.sleep(0.1)
    await card.play(1.1)
    assert audio.current_widget("principal") == 7
    # L'ancien s'annonce fini tout de suite, une seule fois ; ensuite on n'entend plus parler que du nouveau.
    end = sent.index((7, "a.wav", True))
    assert (7, "a.wav", False) not in sent[end:] and sent.count((7, "a.wav", True)) == 1
    assert [m for m in sent if m[0] == "led"] == [("led", "rest"), ("led", "playing")]


async def test_from_a_script(card):
    api = AudioApi()
    first = asyncio.create_task(api.play("a.wav"))
    await _settle()
    second = asyncio.create_task(api.crossfade("b.wav", 1, volume=0.5))
    await _settle()
    assert await card.play(1.1) == pytest.approx(0.05)
    assert first.cancelled()
    api.stop("principal")
    await asyncio.gather(second, return_exceptions=True)
    assert card.streams == []


# --- Lecture audio et ses voisins : enchaîner sur un même groupe (BUG-097), superposer (BUG-098) ---


@pytest.mark.parametrize("kind", ["audio_output", "audio_toggle", "audio_bank_play"])
@pytest.mark.parametrize("first", ["audio_output", "audio_crossfade"])
async def test_any_playback_can_follow_the_end_of_another(card, press, first, kind):
    task = await press(
        _flow(("a", first, {"file": "court.wav", "fade": 0}), ("b", kind, {"file": "a.wav"}), edges=(("a", "on_end", "b"),)),
        widget_id=None,
    )
    await card.play(0.6)
    assert await card.play(0.1) == pytest.approx(0.5)
    await card.play(100)
    assert _steps(task) == {"a": "on_end", "b": "on_end"}


async def test_a_playback_can_replace_the_sound_whose_cue_it_is(card, press):
    task = await press(
        _flow(
            ("a", "audio_output", {"file": "a.wav"}),
            ("d", "delay", {"seconds": 0.05}),
            ("b", "audio_output", {"file": "b.wav"}),
            ("d2", "delay", {"seconds": 0.05}),
            ("c", "audio_output", {"file": "court.wav"}),
            edges=(("a", "on_start", "d"), ("d", "default", "b"), ("b", "on_start", "d2"), ("d2", "default", "c")),
        )
    )
    await asyncio.sleep(0.25)
    assert len(card.streams) == 1
    await card.play(1)
    assert _steps(task) == {"a": "annulé", "d": "default", "b": "annulé", "d2": "default", "c": "on_end"}


async def test_two_sounds_in_a_row_from_a_script(card):
    async def script():
        await AudioApi().play("court.wav")
        await AudioApi().play("court.wav")
        return "fini"

    task = asyncio.create_task(script())
    for _ in range(2):
        await _settle()
        assert await card.play(0.1) == pytest.approx(0.1)
        await card.play(0.6)
    assert await asyncio.wait_for(task, 1) == "fini"


async def _layers(press, *files: str) -> list[asyncio.Task]:
    return [await press("audio_output", {"file": file, "mode": "layer"}) for file in files]


@pytest.mark.parametrize("how", ["audio_stop", "panic", "audio_output", "audio_fade_in", "audio_crossfade"])
async def test_layered_sounds_all_give_way(card, press, how):
    tasks = await _layers(press, "a.wav", "b.wav", "a.wav")
    assert await card.play(0.1) == pytest.approx(1.1)
    await press(how, {} if how in ("audio_stop", "panic") else {"file": "c.wav", "fade": 1})
    left = await card.play(1.1)
    assert left == (0 if how in ("audio_stop", "panic") else pytest.approx(0.02))
    assert [_steps(t) for t in tasks] == [{"b": "annulé"}] * 3


async def test_fading_stop_takes_every_layer_down(card, press):
    await _layers(press, "a.wav", "a.wav")
    stopping = await press("audio_stop", {"fade": 0.2})
    assert await card.play(0.1) < 1.0
    assert await card.play(0.15) < 0.5  # celui du dessous est parti, l'autre suit l'horloge de l'arrêt
    await asyncio.wait_for(stopping, 2)
    await _settle()
    assert card.streams == []


async def test_the_group_volume_moves_every_layer_and_keeps_the_balance(card, press):
    """BUG-128. a (crête 0,5) à 40 %, puis b (crête 0,1) à 80 % par-dessus : le premier vaut la moitié du groupe."""
    await press("audio_output", {"file": "a.wav", "mode": "layer", "volume": 40})
    await press("audio_output", {"file": "court.wav", "mode": "layer", "volume": 80})
    assert await card.play(0.05) == pytest.approx(0.5 * 0.4 + 0.1 * 0.8)
    for volume in (80, 40, 0, 40):  # régler le volume déjà en place ne change rien ; de zéro, l'équilibre revient
        await press("audio_set_volume", {"volume": volume})
        assert await card.play(0.05) == pytest.approx(0.5 * volume / 200 + 0.1 * volume / 100)
    await card.play(0.6)  # le plus récent est fini : le groupe, c'est l'autre
    await press("audio_set_volume", {"volume": 60})
    assert await card.play(0.05) == pytest.approx(0.5 * 0.6)


async def test_a_third_layer_keeps_the_two_below_in_proportion(card, press):
    await _layers(press, "a.wav", "a.wav")
    await press("audio_set_volume", {"volume": 50})
    await press("audio_output", {"file": "court.wav", "mode": "layer", "volume": 100})
    await press("audio_set_volume", {"volume": 20})
    assert await card.play(0.05) == pytest.approx(0.5 * (0.1 + 0.1) + 0.1 * 0.2)
    await card.play(0.6)
    await press("audio_set_volume", {"volume": 40})
    assert await card.play(0.05) == pytest.approx(0.5 * (0.4 + 0.4))


async def test_when_the_last_layer_ends_the_group_falls_back_on_the_previous_one(card, press):
    await _layers(press, "a.wav", "court.wav")
    await card.play(0.6)
    assert audio.status("principal") == "playing"
    await press("audio_set_volume", {"volume": 20})
    assert await card.play(0.1) == pytest.approx(0.1)
    await press("audio_stop", {})
    assert card.streams == []


async def test_a_lower_layer_ending_leaves_the_last_one_in_charge(card, press):
    await _layers(press, "court.wav", "a.wav")
    await card.play(0.6)
    await press("audio_set_volume", {"volume": 20})
    assert await card.play(0.1) == pytest.approx(0.1)


async def test_two_exclusive_presses_at_once_leave_one_sound(card, press, db_session):
    await press("audio_output", {"file": "a.wav"})
    graphs = [_flow(("b", "audio_output", {"file": file})) for file in ("b.wav", "c.wav")]
    tasks = [asyncio.create_task(run_flow(graph, {}, db_session)) for graph in graphs]
    await _settle()
    assert len(card.streams) == 1
    audio.stop("principal")
    await asyncio.wait_for(asyncio.gather(*tasks), 1)
    assert card.streams == []


# --- Un arrêt posé dans la suite du son qu'il arrête (BUG-099) ---


def _stop_in_a_cue(stop: tuple[str, dict]) -> dict:
    """Son -> on_start -> délai -> arrêt -> suite, et une autre action en attente sur la même branche."""
    return _flow(
        ("a", "audio_output", {"file": "a.wav"}),
        ("d", "delay", {"seconds": 0.05}),
        ("s", *stop),
        ("suite", "toggle_state", {}),
        ("tard", "delay", {"seconds": 0.5}),
        ("lumiere", "toggle_state", {}),
        edges=(("a", "on_start", "d"), ("d", "default", "s"), ("s", "default", "suite"), ("a", "on_start", "tard"), ("tard", "default", "lumiere")),
    )


@pytest.mark.parametrize("fade", [0, 0.1])
async def test_what_follows_a_stop_in_a_cue_still_runs(card, press, fade):
    task = await press(_stop_in_a_cue(("audio_stop", {"fade": fade})))
    await asyncio.sleep(0.3)
    assert card.streams == [] and audio.status("principal") == "stopped"
    await asyncio.sleep(0.5)
    steps = _steps(task)
    assert steps["a"] == "annulé" and "suite" in steps and "lumiere" in steps


async def test_that_branch_can_still_be_stopped_from_another_pad(card, press):
    task = await press(_stop_in_a_cue(("audio_stop", {})))
    await asyncio.sleep(0.1)
    await press("audio_stop", {})
    steps = _steps(task)
    assert "suite" in steps and "lumiere" not in steps


async def test_what_follows_a_panic_in_a_cue_runs_but_pending_waits_do_not(card, press, monkeypatch):
    # Les packs coupent l'un après l'autre : s'annuler soi-même au tour du son laissait les suivants jouer.
    reached = []

    async def next_pack(_session):
        await asyncio.sleep(0)
        reached.append(True)

    listeners = extensions.listeners
    monkeypatch.setattr(extensions, "listeners", lambda event: [*listeners(event), *([next_pack] if event == "panic" else [])])
    task = await press(_stop_in_a_cue(("panic", {})))
    await asyncio.sleep(0.2)
    assert card.streams == []
    steps = _steps(task)
    assert "suite" in steps and "lumiere" not in steps
    assert reached


async def test_a_stop_after_the_end_of_the_sound_lets_the_rest_run(card, press):
    task = await press(
        _flow(
            ("a", "audio_output", {"file": "court.wav"}),
            ("s", "audio_stop", {}),
            ("suite", "toggle_state", {}),
            edges=(("a", "on_end", "s"), ("s", "default", "suite")),
        )
    )
    await card.play(0.6)
    assert "suite" in _steps(task)
