"""La vitesse de lecture (DJ-02) : le vrai lecteur sur une carte son simulée qui date ses blocs comme une vraie, avec
sa réserve, et deux groupes jamais servis au même instant. Puis la vue *DJ* : taper le tempo, caler, mesurer."""

import asyncio
import random
from types import SimpleNamespace

import numpy as np
import pytest
import sounddevice as sd
import soundfile as sf
from sqlmodel import Session, SQLModel, create_engine, select

import live
from blocks.engine import run_flow
from models import BlockFlow, Project, View, Widget
from packs.audio import engine as audio, files as audio_files, pads
from packs.audio.api import AudioApi
from packs.audio.blocks import audio_speed
from packs.exemples import premier_lancement
from packs.exemples.vues import dj

RATE = 44100
BLOCK = 512
api = AudioApi()


class Carte:
    """Son temps n'avance qu'à la main. Chaque flux est servi à son propre rythme, `RESERVE` à l'avance."""

    RESERVE = 0.03

    def __init__(self) -> None:
        self.now, self.streams = 1.0, []

    def open(self, samplerate, channels, callback, finished_callback, **_kwargs):
        stream = Flux(self, channels, callback, finished_callback)
        self.last = stream
        return stream

    async def play(self, seconds: float) -> None:
        end = self.now + seconds
        while self.streams and (stream := min(self.streams, key=lambda s: s.next)).next <= end:
            self.now = max(self.now, stream.next)
            stream.pull()
        self.now = end
        await asyncio.sleep(0.005)


class Flux:
    def __init__(self, card, channels, callback, finished) -> None:
        self.card, self.channels, self.callback, self.finished = card, channels, callback, finished
        self.blocks: list = []

    @property
    def time(self) -> float:
        return self.card.now

    def start(self) -> None:
        # Le second groupe est servi 7 ms après le premier, le troisième 14 ms après.
        self.next = self.card.now + 0.007 * len(self.card.streams)
        self.began = self.next + self.card.RESERVE
        self.card.streams.append(self)

    def pull(self) -> None:
        out = np.zeros((BLOCK, self.channels), dtype="float32")
        dac = self.began + len(self.blocks) * BLOCK / RATE
        try:
            self.callback(out, BLOCK, SimpleNamespace(outputBufferDacTime=dac), None)
        except sd.CallbackStop:
            self.close()
            self.finished()
        self.blocks.append(out[:, 0])
        self.next += BLOCK / RATE

    @property
    def tape(self) -> np.ndarray:
        return np.concatenate(self.blocks)

    def abort(self) -> None:
        self.close()

    def close(self) -> None:
        if self in self.card.streams:
            self.card.streams.remove(self)


def _sine(hz: float, seconds: float) -> np.ndarray:
    return (0.8 * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)).astype("float32")


def _clicks(tempo: float, first: float, seconds: float) -> np.ndarray:
    """Un petit coup arrondi à chaque temps : son sommet se retrouve à l'échantillon près."""
    out = np.zeros(int(seconds * RATE), dtype="float32")
    shape = 0.9 * np.hanning(201)
    at = first
    while at < seconds - 0.1:
        start = round(at * RATE) - 100
        out[max(0, start) : start + 201] += shape[max(0, -start) :].astype("float32")
        at += 60 / tempo
    return out


def _beats(tape: np.ndarray) -> np.ndarray:
    """Les sommets, en échantillons."""
    level = tape.max() / 2
    inner = (tape[1:-1] > level) & (tape[1:-1] >= tape[:-2]) & (tape[1:-1] > tape[2:])
    return np.flatnonzero(inner) + 1


@pytest.fixture
def card(monkeypatch, tmp_path):
    card = Carte()
    monkeypatch.setattr(sd, "OutputStream", card.open)
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "audio")
    (tmp_path / "audio").mkdir()
    audio._channels.clear()
    audio._cache.clear()
    yield card
    audio._channels.clear()
    audio._cache.clear()


@pytest.fixture
async def launch(card, tmp_path):
    tasks = []

    async def _launch(samples: np.ndarray, how: str = "play", *args, **kwargs) -> tuple[asyncio.Task, Flux]:
        sf.write(tmp_path / "audio" / f"{len(tasks)}.wav", samples, RATE, subtype="FLOAT")
        before = getattr(card, "last", None)
        tasks.append(asyncio.create_task(getattr(api, how)(f"{len(tasks)}.wav", *args, channel="A", **kwargs)))
        for _ in range(200):
            await asyncio.sleep(0.005)
            if getattr(card, "last", None) is not before:
                break
        return tasks[-1], card.last

    yield _launch
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def test_normal_speed_gives_the_file_untouched(card, launch):
    sound = _sine(440, 3)
    task, stream = await launch(sound)
    api.set_speed("A", 1)
    await card.play(1)
    api.set_speed("A", 1.07)
    await card.play(0.5)
    api.set_speed("A", 1)
    done = len(stream.tape)
    at = int(audio.playback_of("A").position)
    await card.play(3)
    assert np.array_equal(stream.tape[:RATE], sound[:RATE])
    after = stream.tape[done : done + RATE]
    assert np.array_equal(after, sound[at : at + RATE])
    assert task.done()


@pytest.mark.parametrize("speed", [0.92, 1.08])
async def test_the_pitch_follows_and_the_sound_ends_when_it_should(card, launch, speed):
    task, stream = await launch(_sine(1000, 4))
    api.set_speed("A", speed)
    await card.play(5)
    heard = np.trim_zeros(stream.tape, "b")
    assert task.done() and len(heard) == pytest.approx(4 * RATE / speed, abs=3)
    expected = 0.8 * np.sin(2 * np.pi * 1000 * speed * np.arange(RATE) / RATE)
    assert np.abs(heard[1000 : RATE] - expected[1000:]).max() < 0.002


async def test_high_notes_stay_clean(card, launch):
    _, stream = await launch(_sine(10_000, 2))
    api.set_speed("A", 1.05)
    await card.play(1)
    expected = 0.8 * np.sin(2 * np.pi * 10_500 * np.arange(RATE // 2) / RATE)
    assert np.abs(stream.tape[1000 : RATE // 2] - expected[1000:]).max() < 0.003


async def test_moving_the_fader_never_clicks(card, launch):
    _, stream = await launch(_sine(200, 20))
    for speed in (1.08, 0.92, 1, 1.0004, 1, 0.5, 2, 1.03, 1):
        api.set_speed("A", speed)
        await card.play(0.2)
    # Le plus grand pas d'un son de 200 Hz lu deux fois plus vite, et rien au-dessus.
    assert np.abs(np.diff(stream.tape)).max() < 0.8 * 2 * np.pi * 400 / RATE * 1.02


async def test_a_loop_keeps_its_length(card, launch):
    """Cent vingt tours : sans report du dépassement, l'écart se verrait."""
    _, stream = await launch(_clicks(120, 0.25, 30))
    playback = audio.playback_of("A")
    playback.loop_start, playback.loop_end = 10 * RATE, 10 * RATE + RATE // 2
    api.seek("A", 10)
    api.set_speed("A", 1.0371)
    await card.play(60)
    beats = _beats(stream.tape)
    turns = np.arange(len(beats))
    assert len(beats) == int(60 * 1.0371 / 0.5)
    assert np.abs(beats - beats[0] - turns * RATE / 2 / 1.0371).max() < 2


async def test_marks_and_jumps_stay_in_file_seconds(card, launch):
    await launch(_sine(200, 30))
    api.set_speed("A", 1.1)
    await card.play(2)
    assert api.position("A") == pytest.approx(2.2, abs=0.02)
    api.loop_mark_start("A")
    await card.play(1)
    assert api.loop_mark_end("A")
    await card.play(5)
    assert 2.2 <= api.position("A") <= 3.32
    api.loop_clear("A")
    api.seek("A", 10)
    assert api.position("A") == 10
    await card.play(1)
    assert api.position("A") == pytest.approx(11.1, abs=0.02)


async def test_an_excerpt_repeats_without_a_seam_then_ends(card, launch):
    # Le passage ne finit pas sur un cycle entier : sans la jonction, chaque tour claquerait.
    task, stream = await launch(_sine(200, 5), "play_excerpt", 1.0, 2.0013, 3)
    api.set_speed("A", 1.08)
    await card.play(4)
    heard = np.trim_zeros(stream.tape)
    assert task.done() and task.exception() is None
    assert len(heard) == pytest.approx(3 * 1.0013 * RATE / 1.08, abs=5)
    assert np.abs(np.diff(np.concatenate([[0], heard, [0]]))).max() < 0.04


async def test_a_fade_lasts_what_it_was_asked(card, launch):
    _, stream = await launch(np.full(RATE * 10, 0.5, dtype="float32"), "fade_in", 2.0)
    api.set_speed("A", 0.5)
    await card.play(3)
    assert stream.tape[RATE] == pytest.approx(0.5 * np.sin(np.pi / 4), abs=0.01)
    assert stream.tape[2 * RATE + BLOCK] == pytest.approx(0.5, abs=1e-4)


async def test_layered_sounds_share_the_speed_and_a_new_sound_forgets_it(card, launch):
    await launch(_sine(200, 30))
    below = audio.playback_of("A")
    api.set_speed("A", 1.04)
    await launch(_sine(300, 30), mode="layer")
    above = audio.playback_of("A")
    assert above is not below and above.speed == 1.04
    api.set_speed("A", 0.95)
    assert (above.speed, below.speed) == (0.95, 0.95)
    await launch(_sine(200, 30))
    assert api.speed("A") == 1
    api.set_speed("A", 9)
    assert api.speed("A") == audio.MAX_SPEED
    api.set_speed("A", float("nan"))
    assert api.speed("A") == audio.MAX_SPEED
    api.set_speed("personne", 1.1)
    assert api.speed("personne") is None and api.heard("personne") is None


async def test_heard_is_what_leaves_the_speakers(card, launch):
    _, stream = await launch(_sine(200, 30))
    api.set_speed("A", 1.1)
    await card.play(2.0034)
    out = (card.now - stream.began) * 1.1
    assert api.heard("A") == pytest.approx(out, abs=1e-4)
    assert api.position("A") > out + 0.03  # la réserve de la carte
    api.pause("A")
    await card.play(0.1)
    assert api.heard("A") == api.position("A")


@pytest.mark.parametrize("v, speed", [(0, 0.92), (0.5, 1), (0.508, 1), (1, 1.08), ("?", 1), (None, 1)])
async def test_the_fader_block(card, launch, v, speed):
    await launch(_sine(200, 5))
    api.set_speed("A", 1.5)
    await audio_speed.run({"v": v}, {"channel": "A", "range": 8}, SimpleNamespace(audio=api))
    assert api.speed("A") == pytest.approx(speed)


# --- La vue DJ ---


class Regie:
    """La vue *DJ* d'une installation neuve : on touche ses widgets, ses vrais flows tournent."""

    def __init__(self, engine, card) -> None:
        self.engine, self.card, self.tasks = engine, card, []
        with Session(engine) as session:
            self.view = session.exec(select(View).where(View.name == dj.TITRE)).one().id
            self.widgets = [
                (w.id, w.local_no, w.kind, w.style.get("label")) for w in session.exec(select(Widget).where(Widget.view_id == self.view))
            ]

    def id(self, label: str, nth: int = 0) -> int:
        return sorted((no, i) for i, no, _, name in self.widgets if name == label)[nth][1]

    def touch(self, label: str, nth: int = 0, **ctx) -> asyncio.Task:
        async def flow() -> None:
            with Session(self.engine) as session:
                widget = self.id(label, nth)
                graph = session.exec(select(BlockFlow).where(BlockFlow.widget_id == widget)).one().graph_data
                result = await run_flow(graph, {**ctx, "widget_id": widget, "view_id": self.view}, session)
                assert not [s.error for s in result.steps if s.error]

        self.tasks.append(asyncio.create_task(flow()))
        return self.tasks[-1]

    def marks(self, nth: int, file: str) -> dict:
        with Session(self.engine) as session:
            return session.get(Widget, self.id(f"Morceaux {'AB'[nth]}")).style["reperes"].get(file, {})

    async def start(self, nth: int, file: str) -> None:
        await self.touch(f"Morceaux {'AB'[nth]}", file=file)
        self.touch("LECTURE", nth)
        for _ in range(400):
            await asyncio.sleep(0.005)
            playback = audio.playback_of(f"Platine {'AB'[nth]}")
            if playback is not None and playback.volume > 0:
                break
        await asyncio.sleep(0.1)  # le retour au début suit le volume

    async def tap(self, nth: int, tempo: float, first: float, taps: int, shake: random.Random) -> None:
        """Tape sur les temps qu'on entend, avec un doigt qui tremble."""
        name = f"Platine {'AB'[nth]}"
        period = 60 / tempo
        beat = int((api.heard(name) - first) / period) + 2
        for i in range(beat, beat + taps):
            wait = (first + i * period - api.heard(name)) / api.speed(name) + shake.gauss(0, 0.01)
            await self.card.play(max(0.0, wait))
            await self.touch("Tempo", nth)


@pytest.fixture
async def regie(card, monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'essai.db'}")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(premier_lancement, "_marker", lambda: tmp_path / "exemples-ajoutes")
    monkeypatch.setattr(audio, "_led_state", lambda *a: None)
    monkeypatch.setattr(pads, "push", lambda *a: None)
    import extensions

    stores = {name: tmp_path / "audio" for name in extensions.file_stores()}
    monkeypatch.setattr(extensions, "file_stores", lambda: stores)
    with Session(engine) as session:
        session.add(Project(name="Défaut"))
        session.commit()
    premier_lancement.run(engine)
    sent: list[dict] = []

    async def broadcast(message):
        sent.append(message)

    monkeypatch.setattr(live, "broadcast", broadcast)
    regie = Regie(engine, card)
    regie.sent = sent
    yield regie
    audio.stop_all()
    for task in regie.tasks:
        task.cancel()
    await asyncio.gather(*regie.tasks, return_exceptions=True)
    from runtime_state import clear

    clear("view", regie.view)


def _gap_ms(stream_a, stream_b, since: float, seconds: float) -> float:
    """Le plus grand écart entre un temps de A et le temps de B le plus proche, en millisecondes."""
    beats = []
    for stream in (stream_a, stream_b):
        at = stream.began + _beats(stream.tape) / RATE
        beats.append(at[(at > since) & (at < since + seconds)])
    a, b = beats
    assert len(a) > seconds and abs(len(a) - len(b)) <= 1
    return 1000 * max(np.abs(b - beat).min() for beat in a[1:-1])


async def test_two_songs_matched_by_ear_stay_together_for_a_minute(regie, card, tmp_path):
    for file, tempo, first in (("a.wav", 126, 0.31), ("b.wav", 117, 0.12)):
        sf.write(tmp_path / "audio" / file, _clicks(tempo, first, 120), RATE, subtype="FLOAT")
    shake = random.Random(3)
    await regie.start(0, "a.wav")
    stream_a = card.last
    await card.play(3.21)
    await regie.start(1, "b.wav")
    stream_b = card.last
    assert stream_a is not stream_b
    await regie.touch("Vitesse", 0, v=0.62)  # l'autre platine n'est pas à sa vitesse normale
    await regie.tap(0, 126, 0.31, 16, shake)
    await regie.tap(1, 117, 0.12, 16, shake)
    assert regie.marks(0, "a.wav")["tempo"] == 126 and regie.marks(1, "b.wav")["tempo"] == 117

    regie.touch("Caler B")
    await asyncio.sleep(0.1)
    assert api.speed("Platine B") == pytest.approx(126 / 117 * api.speed("Platine A"))
    since = card.now + 0.1
    await card.play(61)
    gap = _gap_ms(stream_a, stream_b, since, 60)
    assert gap < 10
    fader = [m["v"] for m in regie.sent if m.get("type") == "widget_value" and m["widget_id"] == regie.id("Vitesse", 1)]
    assert fader[-1] == pytest.approx(0.5 + (api.speed("Platine B") - 1) / 0.32)


async def test_the_two_example_songs_match_at_once(regie, card):
    """Leur tempo est livré avec la vue : rien à taper."""
    await regie.start(0, "exemples/musiques/minuit.flac")
    await card.play(1.137)
    await regie.start(1, "exemples/musiques/plein-soleil.flac")
    await regie.touch("Vitesse", 0, v=0.9)
    await card.play(0.2)
    regie.touch("Caler B")
    await asyncio.sleep(0.1)
    await card.play(20)
    phase = (api.heard("Platine A") - api.heard("Platine B")) % 0.5
    assert min(phase, 0.5 - phase) < 0.001


async def test_what_cannot_be_matched_changes_nothing(regie, card, tmp_path):
    sf.write(tmp_path / "audio" / "lent.wav", _clicks(90, 0, 60), RATE, subtype="FLOAT")
    await regie.start(0, "exemples/musiques/minuit.flac")
    await regie.start(1, "lent.wav")
    await card.play(0.5)
    pad = regie.id("Caler B")

    async def refused() -> None:
        before = len(regie.sent)
        await regie.touch("Caler B")
        assert [m["color"] for m in regie.sent[before:] if m.get("widget_id") == pad] == [dj.STOP, dj.GRIS]
        assert api.speed("Platine B") == 1

    await refused()  # pas de tempo
    await regie.tap(1, 90, 0, 16, random.Random(1))
    assert regie.marks(1, "lent.wav")["tempo"] == 90
    await refused()  # 90 contre 120 : hors de la course du fader

    await regie.touch("Effacer", 1)
    await regie.touch("Tempo", 1)
    assert "tempo" not in regie.marks(1, "lent.wav")
    await regie.touch("Tempo", 1)
    assert "tempo" not in regie.marks(1, "lent.wav")  # un appui seul ne dit rien
