import asyncio
import random

from packs.dmx import effects
from packs.sequences import engine as sequence_engine
from blocks import run_flow
from blocks.pl import Pl
from models import Device
from factories import make_fixture
from packs.dmx import transport as dmx


def _sample(shape, t, index=0, count=1, **kw):
    params = {"period": 2.0, "spread": 0.0, "width": 1, "lo": 0, "hi": 100, "noise": effects._Noise(random.Random(1))}
    return effects.sample(shape, t, index, count, **{**params, **kw})


def test_sine_triangle_square_hit_their_extremes():
    assert _sample("sine", 0) == 0 and round(_sample("sine", 1)) == 100  # période 2 : max à mi-cycle
    assert _sample("triangle", 0) == 0 and _sample("triangle", 1) == 100 and _sample("triangle", 0.5) == 50
    assert _sample("square", 0.5) == 100 and _sample("square", 1.5) == 0


def test_spread_offsets_elements_within_the_cycle():
    # 2 projecteurs répartis sur tout le cycle : le second est à mi-cycle du premier.
    assert _sample("sine", 0, index=0, count=2, spread=1) == 0
    assert round(_sample("sine", 0, index=1, count=2, spread=1)) == 100


def test_chase_lights_one_fixture_after_the_other():
    def lit(t):
        return [i for i in range(3) if _sample("chase", t, index=i, count=3) == 100]

    assert [lit(0.0), lit(0.7), lit(1.4), lit(2.1)] == [[0], [1], [2], [0]]  # tour de 2 s pour 3 projecteurs
    assert [i for i in range(3) if _sample("chase", 0.0, index=i, count=3, width=2) == 100] == [0, 1]


def test_random_stays_within_bounds_and_is_continuous():
    noise = effects._Noise(random.Random(3))
    values = [_sample("random", t / 20, noise=noise, lo=10, hi=20) for t in range(200)]
    assert all(10 <= v <= 20 for v in values)
    assert max(abs(a - b) for a, b in zip(values, values[1:])) < 5  # lissé : pas de saut d'une image à l'autre


def test_parse_channels():
    assert effects.parse_channels("1, 3-5") == [1, 3, 4, 5]
    assert effects.parse_channels("5-3") == [5, 4, 3]
    assert effects.parse_channels("") == []
    try:
        effects.parse_channels("a")
    except ValueError:
        return
    raise AssertionError("ValueError attendue")


def _device(db_session) -> Device:
    device = Device(name="Effet", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    return device


async def _start(db_session, device, **kw):
    await effects.start("t", [(device.id, 1)], bind=db_session.get_bind(), shape="triangle", period=0.4, **kw)


async def test_effect_animates_then_restores_the_previous_value(db_session):
    device = _device(db_session)
    dmx.set_channels(device.id, {1: 77})

    await _start(db_session, device, duration=0.5)
    seen = set()
    for _ in range(12):
        seen.add(dmx.get_channels(device.id)[0])
        await asyncio.sleep(0.05)

    assert len(seen) > 4 and max(seen) > 150  # ça bouge vraiment
    await asyncio.sleep(0.2)
    assert dmx.get_channels(device.id)[0] == 77 and "t" not in effects._running


async def test_stop_keep_leaves_last_value_and_restore_returns_previous(db_session):
    device = _device(db_session)
    dmx.set_channels(device.id, {1: 50})
    await _start(db_session, device)
    await asyncio.sleep(0.15)
    await effects.stop("t", restore=False)
    kept = dmx.get_channels(device.id)[0]
    assert kept != 50 and not effects._running

    dmx.set_channels(device.id, {1: 50})
    await _start(db_session, device)
    await asyncio.sleep(0.15)
    await effects.stop("t")
    assert dmx.get_channels(device.id)[0] == 50


async def test_another_send_takes_the_channel_over_and_the_effect_ends_on_its_own(db_session):
    device = _device(db_session)
    await _start(db_session, device)
    await asyncio.sleep(0.1)
    await Pl(db_session, fire=None).dmx.send(device.id, {1: 10})
    await asyncio.sleep(0.15)

    assert effects._running == {} and dmx.get_channels(device.id)[0] == 10  # pas de restitution par-dessus


async def test_restarting_the_same_name_replaces_the_effect(db_session):
    device = _device(db_session)
    await _start(db_session, device)
    first = effects._running["t"]
    await _start(db_session, device)
    assert effects._running["t"] is not first and first.task.done()
    await effects.stop_all()


async def test_panic_stops_effects_without_restoring_over_the_blackout(db_session):
    device = _device(db_session)
    dmx.set_channels(device.id, {1: 200})
    await _start(db_session, device)
    await asyncio.sleep(0.1)

    await Pl(db_session, fire=None).panic()
    await asyncio.sleep(0.15)

    assert effects._running == {} and dmx.get_channels(device.id)[0] == 0


async def test_effect_block_animates_fixtures_role_and_reports_errors(db_session):
    device = _device(db_session)
    fixtures = [
        make_fixture(name=f"P{i}", device_id=device.id, base_channel=1 + i * 4, roles={"dimmer": 1}) for i in range(3)
    ]
    db_session.add_all(fixtures)
    db_session.commit()

    def graph(**data):
        return {
            "nodes": [{"id": "t1", "type": "trigger"}, {"id": "e", "type": "effect_fixtures", "data": data}],
            "edges": [{"id": "x", "source": "t1", "target": "e"}],
        }

    log = await run_flow(
        graph(name="ch", shape="chase", period=0.6, fixture_ids=[f.id for f in fixtures], role="dimmer"), {}, db_session
    )
    assert log.steps[0].handle == "success"
    await asyncio.sleep(0.1)
    assert [dmx.get_channels(device.id)[c - 1] for c in (2, 6, 10)] == [255, 0, 0]  # 1er projecteur allumé
    await effects.stop_all()

    empty = await run_flow(graph(name="ch", fixture_ids=[], role="dimmer"), {}, db_session)
    assert empty.steps[0].handle == "error"


async def test_effect_stop_block_stops_by_name(db_session):
    device = _device(db_session)
    await _start(db_session, device)
    stop = {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "s", "type": "effect_stop", "data": {"name": "t"}}],
        "edges": [{"id": "x", "source": "t1", "target": "s"}],
    }
    await run_flow(stop, {}, db_session)
    assert effects._running == {}


def test_a_timeline_effect_lasts_as_long_as_its_block():
    block = {"type": "effect_fixtures", "start": 2.0, "duration": 6.0, "config": {"duration": 0}}
    assert sequence_engine._block_config(block, 2.0)["duration"] == 6.0
    assert sequence_engine._block_config(block, 5.0)["duration"] == 3.0  # après un seek, ce qui reste
    assert sequence_engine._block_config({**block, "config": {"duration": 4}}, 2.0)["duration"] == 4
