import asyncio

import pytest

import live
from packs.sequences import engine as sequence_engine
from blocks import run_flow
from blocks.pl import Pl
from errors import InvalidSequenceError
from models import Device
from factories import make_sequence
from packs.dmx import effects, transport as dmx
from packs.sequences.service import resolve_timing, total_duration


def _block(block_id, start=0.0, duration=0.0, track="t1", **extra):
    return {"id": block_id, "track_id": track, "timing_mode": "absolute", "start": start, "duration": duration, **extra}


def _dmx_block(block_id, device_id, value, start, channel=1, **extra):
    config = {"device_id": device_id, "channels": [{"channel": channel, "value": value}], "fade": 0}
    return _block(block_id, start=start, type="dmx_channels", config=config, **extra)


def _sequence(blocks, tracks=None, sequence_id=1):
    return {"id": sequence_id, "project_id": 1, "name": "Test", "tracks": tracks or [{"id": "t1", "muted": False}], "blocks": blocks}


# --- timing pur ---------------------------------------------------------------------------------


def test_resolve_timing_chains_relative_blocks():
    blocks = [
        _block("a", start=1.0, duration=2.0),
        _block("b", duration=1.0, timing_mode="relative", relative_to="a", relative_offset=0.5),
        _block("c", duration=1.0, timing_mode="relative", relative_to="b", relative_offset=0.0),
    ]
    starts = {b["id"]: b["start"] for b in resolve_timing(blocks)}
    assert starts == {"a": 1.0, "b": 3.5, "c": 4.5}
    assert total_duration(resolve_timing(blocks)) == 5.5


def test_resolve_timing_never_goes_before_zero():
    blocks = [_block("a", start=0.0, duration=1.0), _block("b", timing_mode="relative", relative_to="a", relative_offset=-5)]
    assert resolve_timing(blocks)[1]["start"] == 0.0


def test_resolve_timing_rejects_cycles_and_unknown_references():
    cycle = [
        _block("a", timing_mode="relative", relative_to="b"),
        _block("b", timing_mode="relative", relative_to="a"),
    ]
    with pytest.raises(InvalidSequenceError, match="circulaire"):
        resolve_timing(cycle)
    with pytest.raises(InvalidSequenceError, match="inconnu"):
        resolve_timing([_block("a", timing_mode="relative", relative_to="nope")])


def test_block_config_fade_defaults_to_block_duration_but_explicit_fade_wins():
    dmx_cue = {"type": "dmx_channels", "start": 2.0, "duration": 3.0, "config": {}}
    assert sequence_engine._block_config(dmx_cue, 0.0)["fade"] == 3.0
    assert sequence_engine._block_config({**dmx_cue, "config": {"fade": 0}}, 0.0)["fade"] == 0  # 0 explicite = instantané
    assert sequence_engine._block_config(dmx_cue, 3.0)["fade"] == 2.0  # seek en plein fondu : reste 2 s
    audio = {"type": "audio_output", "start": 1.0, "duration": 10.0, "config": {"start_at": 4}}
    assert sequence_engine._block_config(audio, 3.0)["start_at"] == 6.0  # reprend 2 s plus loin
    assert "fade" not in sequence_engine._block_config(audio, 0.0)


# --- API ----------------------------------------------------------------------------------------


def test_api_crud_resolves_relative_start_and_validates(client):
    body = {
        "name": "Acte 1",
        "tracks": [{"id": "t1", "name": "Lumières"}],
        "blocks": [
            {"id": "a", "track_id": "t1", "start": 1.0, "duration": 2.0, "type": "dmx_channels"},
            {"id": "b", "track_id": "t1", "timing_mode": "relative", "relative_to": "a", "relative_offset": 1.0, "type": "dmx_channels"},
        ],
        "project_id": 1,
    }
    created = client.post("/api/sequences", json=body)
    assert created.status_code == 201
    assert [b["start"] for b in created.json()["blocks"]] == [1.0, 4.0]

    sequence_id = created.json()["id"]
    assert client.get("/api/sequences", params={"project_id": 1}).json()[0]["id"] == sequence_id

    patched = client.patch(f"/api/sequences/{sequence_id}", json={"blocks": [{**body["blocks"][0], "duration": 5.0}, body["blocks"][1]]})
    assert [b["start"] for b in patched.json()["blocks"]] == [1.0, 7.0]  # le relatif suit

    bad_track = {**body, "blocks": [{"id": "x", "track_id": "inconnue", "type": "dmx_channels"}]}
    assert client.post("/api/sequences", json=bad_track).status_code == 422
    cycle = [
        {"id": "a", "track_id": "t1", "timing_mode": "relative", "relative_to": "b", "type": "dmx_channels"},
        {"id": "b", "track_id": "t1", "timing_mode": "relative", "relative_to": "a", "type": "dmx_channels"},
    ]
    assert client.patch(f"/api/sequences/{sequence_id}", json={"blocks": cycle}).status_code == 422

    copy = client.post(f"/api/sequences/{sequence_id}/duplicate").json()
    assert copy["name"] == "Acte 1 (copie)" and copy["id"] != sequence_id
    assert client.delete(f"/api/sequences/{sequence_id}").status_code == 204
    assert client.get(f"/api/sequences/{sequence_id}").status_code == 404


# --- moteur (timing réel) -----------------------------------------------------------------------


@pytest.fixture
def engine_env(db_session, monkeypatch):
    sequence_engine.configure(db_session.get_bind())
    events: list[tuple[str, object, float]] = []

    async def record(message: dict) -> None:
        if message["type"] in ("sequence_block_fired", "sequence_finished"):
            events.append((message["type"], message.get("block_id", message.get("sequence_id")), asyncio.get_running_loop().time()))

    monkeypatch.setattr(live, "broadcast", record)
    device = Device(name="Seq", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    yield device, events
    sequence_engine._runs.clear()
    sequence_engine.configure()


async def test_engine_fires_blocks_in_order_on_time_and_in_order_of_the_timeline(engine_env):
    device, events = engine_env
    sequence = _sequence([_dmx_block("late", device.id, 20, start=0.3), _dmx_block("early", device.id, 10, start=0.1)])
    loop = asyncio.get_running_loop()

    t0 = loop.time()
    await sequence_engine.play(sequence)
    await asyncio.sleep(0.2)
    assert dmx.get_channels(device.id)[0] == 10
    await asyncio.sleep(0.25)
    assert dmx.get_channels(device.id)[0] == 20

    fired = [(block_id, at - t0) for kind, block_id, at in events if kind == "sequence_block_fired"]
    assert [block_id for block_id, _ in fired] == ["early", "late"]
    for (block_id, elapsed), expected in zip(fired, (0.1, 0.3)):
        assert abs(elapsed - (expected + sequence_engine.PREROLL)) < 0.04, f"{block_id} à {elapsed:.3f}s"
    assert sequence_engine.status(1)["running"] is False  # fin naturelle atteinte (durée 0.3)


async def test_stop_cancels_pending_blocks_and_muted_tracks_are_skipped(engine_env):
    device, events = engine_env
    tracks = [{"id": "t1", "muted": False}, {"id": "mute", "muted": True}]
    sequence = _sequence([_dmx_block("later", device.id, 99, start=0.4), _dmx_block("silenced", device.id, 77, start=0.05, track="mute")], tracks)

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.1)
    assert await sequence_engine.stop(1) is True
    await asyncio.sleep(0.5)

    assert dmx.get_channels(device.id)[0] == 0
    assert not [e for e in events if e[0] == "sequence_block_fired"]
    assert await sequence_engine.stop(1) is False  # déjà arrêtée


async def test_seek_skips_past_blocks_and_replays_from_new_position(engine_env):
    device, events = engine_env
    sequence = _sequence([_dmx_block("past", device.id, 11, start=0.2), _dmx_block("target", device.id, 22, start=1.0)])

    await sequence_engine.play(sequence)
    await sequence_engine.seek(1, 0.9)
    await asyncio.sleep(0.25)

    assert [e[1] for e in events if e[0] == "sequence_block_fired"] == ["target"]
    assert dmx.get_channels(device.id)[0] == 22


async def test_loop_repeats_and_an_empty_looping_sequence_just_ends(engine_env):
    device, events = engine_env
    await sequence_engine.play(_sequence([_dmx_block("tick", device.id, 5, start=0.0, duration=0.2)]), loop=True)
    await asyncio.sleep(0.7)
    await sequence_engine.stop(1)
    assert len([e for e in events if e[0] == "sequence_block_fired"]) >= 3

    await sequence_engine.play(_sequence([], sequence_id=2), loop=True)  # ne doit pas tourner à vide
    await asyncio.sleep(0.15)
    assert sequence_engine.status(2)["running"] is False


async def test_panic_stops_running_sequences_even_when_called_from_inside_one(engine_env, db_session):
    device, events = engine_env
    dmx.set_channels(device.id, {5: 200})  # allumé : seul un panic réellement exécuté jusqu'au bout le met à 0
    sequence = _sequence(
        [
            _block("panic", start=0.1, type="panic", config={}),  # un bloc de la séquence qui déclenche le panic
            _dmx_block("never", device.id, 88, start=0.4),
        ]
    )

    await sequence_engine.play(sequence)
    await asyncio.wait_for(asyncio.sleep(0.6), timeout=3)  # pas d'interblocage

    assert [e[1] for e in events if e[0] == "sequence_block_fired"] == ["panic"]
    assert dmx.get_channels(device.id)[0] == 0  # "never" n'a jamais été joué
    assert dmx.get_channels(device.id)[4] == 0  # et le panic est allé au bout (noir fait), sans s'annuler lui-même
    assert sequence_engine.status(1)["running"] is False


async def test_play_sequence_block_starts_and_stops_a_stored_sequence(engine_env, db_session):
    
    device, events = engine_env
    stored = make_sequence(name="En base", tracks=[{"id": "t1", "muted": False}], blocks=[_dmx_block("b", device.id, 42, start=0.05)])
    db_session.add(stored)
    db_session.commit()
    db_session.refresh(stored)

    def graph(config):
        return {"nodes": [{"id": "t", "type": "trigger"}, {"id": "p", "type": "play_sequence", "data": config}], "edges": [{"id": "e", "source": "t", "target": "p"}]}

    log = await run_flow(graph({"sequence_id": stored.id}), {}, db_session)
    assert log.steps[0].handle == "default"
    await asyncio.sleep(0.2)
    assert dmx.get_channels(device.id)[0] == 42

    missing = await run_flow(graph({"sequence_id": 999}), {}, db_session)
    assert missing.steps[0].handle == "error" and "introuvable" in missing.context["sequence_error"]


async def test_stop_all_sequences_block_stops_every_running_sequence(engine_env, db_session):
    device, events = engine_env
    one = _sequence([_dmx_block("a", device.id, 11, start=0.4)])
    two = _sequence([_dmx_block("b", device.id, 22, start=0.4)], sequence_id=2)
    await sequence_engine.play(one)
    await sequence_engine.play(two)

    graph = {"nodes": [{"id": "t", "type": "trigger"}, {"id": "s", "type": "stop_all_sequences", "data": {}}], "edges": [{"id": "e", "source": "t", "target": "s"}]}
    log = await run_flow(graph, {}, db_session)
    await asyncio.sleep(0.5)

    assert log.steps[0].handle == "default"
    assert not [e for e in events if e[0] == "sequence_block_fired"]  # ni "a" ni "b" n'ont joué
    assert sequence_engine.status(1)["running"] is False and sequence_engine.status(2)["running"] is False


# --- pause / reprise ----------------------------------------------------------------------------


async def test_pause_freezes_the_timeline_and_resume_continues_from_the_same_point(engine_env):
    device, events = engine_env
    sequence = _sequence([_dmx_block("first", device.id, 11, start=0.1), _dmx_block("second", device.id, 22, start=0.5)])

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.25)
    assert await sequence_engine.pause(1) is True
    frozen = sequence_engine.status(1)
    assert frozen["paused"] is True and abs(frozen["position"] - 0.25) < 0.06

    await asyncio.sleep(0.6)  # bien au-delà de l'instant de "second" : il ne doit pas partir pendant la pause
    assert dmx.get_channels(device.id)[0] == 11
    assert abs(sequence_engine.status(1)["position"] - frozen["position"]) < 0.001
    assert await sequence_engine.pause(1) is False  # déjà en pause

    assert await sequence_engine.resume(1) is True
    await asyncio.sleep(0.12)
    assert dmx.get_channels(device.id)[0] == 11  # reste ~0.25 s avant "second"
    await asyncio.sleep(0.3)
    assert dmx.get_channels(device.id)[0] == 22
    assert [e[1] for e in events if e[0] == "sequence_block_fired"] == ["first", "second"]  # rien de relancé


async def test_pause_interrupts_a_running_fade_and_resume_finishes_it(engine_env):
    device, _events = engine_env
    # Fondu de 1 s (durée du bloc) de 0 à 200, démarré à 0.05.
    sequence = _sequence([_dmx_block("fade", device.id, 200, start=0.05, duration=1.0)])
    sequence["blocks"][0]["config"].pop("fade")  # absent = fondu sur la durée du bloc

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.45)
    await sequence_engine.pause(1)
    at_pause = dmx.get_channels(device.id)[0]
    assert 40 < at_pause < 160  # en plein fondu
    await asyncio.sleep(0.3)
    assert dmx.get_channels(device.id)[0] == at_pause  # figé pendant la pause

    await sequence_engine.resume(1)
    await asyncio.sleep(0.8)
    assert dmx.get_channels(device.id)[0] == 200  # le fondu va au bout


async def test_pause_pauses_sounds_without_restarting_them_and_stop_ends_them(engine_env, monkeypatch):
    from packs.audio import engine as audio
    from tests.test_outputs_audio import _FakePauseablePlayer

    device, events = engine_env
    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    sequence = _sequence([_block("son", start=0.05, duration=5, type="audio_output", config={"file": "a.mp3", "channel": "seq"})])

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.3)
    assert audio.status("seq") == "playing"

    await sequence_engine.pause(1)
    assert audio.status("seq") == "paused"
    await sequence_engine.resume(1)
    await asyncio.sleep(0.1)
    assert audio.status("seq") == "playing"
    assert [e[1] for e in events if e[0] == "sequence_block_fired"] == ["son"]  # pas relancé à la reprise

    await sequence_engine.pause(1)
    await sequence_engine.stop(1)  # un arrêt pendant la pause coupe aussi le son
    await asyncio.sleep(0.1)
    assert audio.status("seq") == "stopped"


async def test_stopping_a_sequence_stops_the_effect_it_started(engine_env):
    # DETTE-PACK-SEQ-01 : `sequences` n'importe plus `packs.dmx.effects` en direct, elle passe
    # par le bus d'événements (`extensions.emit_async("sequence_stopped", ...)`) — ce test
    # vérifie que le résultat de bout en bout n'a pas changé.
    device, events = engine_env
    sequence = _sequence(
        [
            _block(
                "fx", start=0.05, duration=10, type="effect_channels",
                config={"name": "seq-fx", "device_id": device.id, "channels": "1", "shape": "sine"},
            )
        ]
    )

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.2)
    assert "seq-fx" in effects._running
    assert effects._running["seq-fx"].owner == sequence["id"]

    await sequence_engine.stop(1)
    await asyncio.sleep(0.05)
    assert "seq-fx" not in effects._running


async def test_seek_while_paused_moves_the_resume_point(engine_env):
    device, events = engine_env
    sequence = _sequence([_dmx_block("early", device.id, 11, start=0.1), _dmx_block("late", device.id, 22, start=1.0)])

    await sequence_engine.play(sequence)
    await asyncio.sleep(0.2)
    await sequence_engine.pause(1)
    await sequence_engine.seek(1, 0.9)
    assert sequence_engine.status(1)["position"] == 0.9 and sequence_engine.status(1)["paused"] is True
    await asyncio.sleep(0.3)
    assert dmx.get_channels(device.id)[0] == 11  # rien n'est parti pendant la pause

    await sequence_engine.resume(1)
    await asyncio.sleep(0.25)
    assert dmx.get_channels(device.id)[0] == 22
