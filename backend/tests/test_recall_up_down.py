"""Le bloc « Rappeler une mémoire (montée et descente) » (MONTEE-01) : un temps pour ce qui monte, un
autre pour ce qui descend."""

import asyncio
import time

import pytest
from blocks import run_flow
from factories import make_fixture, make_scene
from models import Device

from packs.dmx import _panic, effects, grand_master, state, submasters, table
from packs.dmx import transport as dmx
from packs.dmx.api import DmxApi, _fade_owner
from packs.sequences import engine as sequence_engine

UP, DOWN = 0.3, 0.9


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)  # rien ne sort sur le réseau

    def reset():
        grand_master.reset()
        submasters.reset()
        table._before.clear()
        _fade_owner.clear()
        state.leave_blind(apply=False)
        state._touched.clear()
        state._recalled.clear()
        state._programmer_values.clear()
        dmx._buffers.clear()

    reset()
    yield
    reset()


class Show:
    """Deux univers : la face au canal 1, le contre au canal 2 de chacun."""

    def __init__(self, session) -> None:
        self.session = session
        self.a, self.b = (
            self.add(Device(name=name, kind="dmx_artnet", config={"host": "127.0.0.1", "universe": n})).id
            for n, name in enumerate("AB")
        )

    def add(self, row):
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    def scene(self, levels: dict[tuple[int, int], int]) -> int:
        return self.add(make_scene("M", [{"device_id": d, "channel": c, "value": v} for (d, c), v in levels.items()])).id

    async def put(self, levels: dict[tuple[int, int], int]) -> None:
        for (device, channel), value in levels.items():
            await DmxApi(self.session).send(device, {channel: value})

    def out(self, *keys: tuple[int, int]) -> list[int]:
        return [dmx.get_channels(d)[c - 1] for d, c in keys]

    def start(self, scene_id, up=UP, down=DOWN, kind="recall_scene_up_down", **data) -> asyncio.Task:
        node = {"id": "n", "type": kind, "data": {"scene_id": scene_id, "fade_up": up, "fade_down": down, **data}}
        graph = {"nodes": [{"id": "t", "type": "trigger"}, node, {"id": "next", "type": "delay", "data": {"seconds": 0}}],
                 "edges": [{"id": "e", "source": "t", "target": "n"},
                           {"id": "f", "source": "n", "sourceHandle": "success", "target": "next"}]}
        return asyncio.create_task(run_flow(graph, {}, self.session))


def went_on(log) -> bool:
    """Le bloc branché derrière a tourné."""
    return any(step.node_id == "next" for step in log.steps)


@pytest.fixture
async def show(db_session):
    show = Show(db_session)
    await show.put({(show.a, 1): 0, (show.a, 2): 200})
    return show


async def until(started: float, seconds: float) -> None:
    await asyncio.sleep(max(0.0, started + seconds - time.monotonic()))


@pytest.mark.parametrize("up, down", [(0.3, 0.9), (0.9, 0.3)])
async def test_each_direction_has_its_time_and_the_block_lasts_the_longest(show, up, down):
    face, contre = (show.a, 1), (show.a, 2)
    started = time.monotonic()
    task = show.start(show.scene({face: 200, contre: 0}), up, down)
    await until(started, 0.5)
    if up < down:
        assert show.out(face)[0] == 200 and 40 < show.out(contre)[0] < 160
    else:
        assert show.out(contre)[0] == 0 and 40 < show.out(face)[0] < 160
    assert not task.done()
    assert went_on(await task)
    assert show.out(face, contre) == [200, 0]
    assert 0.85 <= time.monotonic() - started <= 1.2
    assert not _fade_owner


@pytest.mark.parametrize("up, down", [(0, 0.6), (0.6, 0)])
async def test_a_zero_time_jumps_while_the_other_side_fades(show, up, down):
    face, contre = (show.a, 1), (show.a, 2)
    task = show.start(show.scene({face: 200, contre: 0}), up, down)
    await asyncio.sleep(0.2)
    values = show.out(face, contre)
    assert values[0 if up == 0 else 1] == (200 if up == 0 else 0)
    assert 20 < values[1 if up == 0 else 0] < 190
    assert went_on(await task)
    assert show.out(face, contre) == [200, 0]


@pytest.mark.parametrize("up, down", [(0, 0), (-3, None), ("", 0)])
async def test_no_time_at_all_is_immediate(show, up, down):
    started = time.monotonic()
    assert went_on(await show.start(show.scene({(show.a, 1): 200, (show.a, 2): 0}), up, down))
    assert show.out((show.a, 1), (show.a, 2)) == [200, 0]
    assert time.monotonic() - started < 0.2


async def test_the_block_lasts_the_same_when_nothing_goes_down(show):
    started = time.monotonic()
    assert went_on(await show.start(show.scene({(show.a, 1): 200, (show.a, 2): 200}), 0.1, 0.5))
    assert 0.45 <= time.monotonic() - started <= 0.8


async def test_up_or_down_is_read_before_the_grand_master(show):
    # Général à 25 % : le contre, demandé à 200, sort à 50. Aller à 100, c'est descendre.
    await grand_master.set_level(type("P", (), {"session": show.session, "dmx": DmxApi(show.session)}), 0.25)
    assert show.out((show.a, 2)) == [50]
    task = show.start(show.scene({(show.a, 2): 100}), up=0, down=0.6)
    await asyncio.sleep(0.2)
    assert 30 < show.out((show.a, 2))[0] < 50  # il descend sur son temps, il n'a pas sauté
    assert went_on(await task)
    assert show.out((show.a, 2)) == [25]


async def test_the_grand_master_moves_without_stopping_it(show):
    task = show.start(show.scene({(show.a, 1): 200, (show.a, 2): 0}), 0.2, 0.5)
    await asyncio.sleep(0.3)
    await grand_master.set_level(type("P", (), {"session": show.session, "dmx": DmxApi(show.session)}), 0.5)
    assert went_on(await task)
    assert show.out((show.a, 1), (show.a, 2)) == [100, 0]


async def test_a_running_fade_counts_from_where_it_is(show):
    # Le canal monte vers 255 et passe à mi-chemin : 40 est en dessous de là où il est, il descend.
    rise = asyncio.create_task(DmxApi(show.session).send(show.a, {1: 255}, fade=0.6))
    await asyncio.sleep(0.3)
    assert show.out((show.a, 1))[0] > 60
    task = show.start(show.scene({(show.a, 1): 40}), up=0, down=0.6)
    await asyncio.sleep(0.15)
    assert 45 < show.out((show.a, 1))[0] < 160
    assert went_on(await task)
    assert show.out((show.a, 1)) == [40]
    await asyncio.gather(rise, return_exceptions=True)
    assert rise.cancelled()


async def test_an_effect_and_the_light_table_hand_over(show):
    await effects.start("e", [(show.a, 1)], bind=show.session.get_bind(), shape="hold", hi=250)
    await table.move(show.session, show.a, {2: 90})
    await asyncio.sleep(0.05)
    task = show.start(show.scene({(show.a, 1): 100, (show.a, 2): 200}), up=0, down=0.5)
    await asyncio.sleep(0.2)
    assert show.out((show.a, 2)) == [200]  # la table l'avait mis à 90 : il monte
    assert 110 < show.out((show.a, 1))[0] < 245  # l'effet le tenait à 250 : il descend
    assert went_on(await task)
    assert show.out((show.a, 1), (show.a, 2)) == [100, 200]
    assert not effects._running and not table.held()


async def test_taking_one_side_lets_the_other_arrive(show):
    scene = show.scene({(show.a, 1): 200, (show.a, 2): 0})
    task = show.start(scene)
    await asyncio.sleep(0.1)
    await show.put({(show.a, 2): 77})
    assert went_on(await task)
    assert show.out((show.a, 1), (show.a, 2)) == [200, 77]

    await show.put({(show.a, 1): 0, (show.a, 2): 200})
    task = show.start(scene)
    await asyncio.sleep(0.1)
    await show.put({(show.a, 1): 33})
    assert went_on(await task)
    assert show.out((show.a, 1), (show.a, 2)) == [33, 0]


async def test_another_recall_stops_the_flow_even_after_the_rise_has_arrived(show):
    scene = show.scene({(show.a, 1): 200, (show.a, 2): 0})
    other = show.scene({(show.a, 1): 10, (show.a, 2): 20})
    for wait in (0.1, 0.5):  # la montée est finie à 0,3
        await show.put({(show.a, 1): 0, (show.a, 2): 200})
        task = show.start(scene)
        await asyncio.sleep(wait)
        assert went_on(await show.start(other, kind="recall_scene", fade=0))
        assert not went_on(await asyncio.wait_for(task, 0.3))
        assert show.out((show.a, 1), (show.a, 2)) == [10, 20]


@pytest.mark.parametrize("kind", ["recall_scene", "dmx_roles"])
async def test_one_universe_taken_over_does_not_stop_the_flow_but_all_of_them_do(show, kind):
    """BUG-108 : un seul univers repris arrêtait la suite, alors que l'autre allait au bout."""
    scene = show.scene({(show.a, 1): 200, (show.b, 1): 200})
    fixtures = [show.add(make_fixture("P", d, 1, {"dimmer": 0})).id for d in (show.a, show.b)]
    roles = [{"role": "dimmer", "source": "fixed", "value": 200}]
    for taken, goes_on in (((show.a,), True), ((show.a, show.b), False)):
        await show.put({(show.a, 1): 0, (show.b, 1): 0})
        task = show.start(scene, kind=kind, fade=0.4, fixture_ids=fixtures, roles=roles)
        await asyncio.sleep(0.1)
        await show.put({(device, 1): 33 for device in taken})
        assert went_on(await asyncio.wait_for(task, 1)) is goes_on
        assert show.out((show.a, 1), (show.b, 1)) == [33, 200 if goes_on else 33]


async def test_panic_goes_black_and_stops_the_flow(show):
    for wait in (0.1, 0.5):
        await show.put({(show.a, 1): 0, (show.a, 2): 200})
        task = show.start(show.scene({(show.a, 1): 200, (show.a, 2): 0}))
        await asyncio.sleep(wait)
        await _panic(show.session)
        assert not went_on(await asyncio.wait_for(task, 0.3))
        await asyncio.sleep(0.1)
        assert show.out((show.a, 1), (show.a, 2)) == [0, 0]


async def test_two_devices_fade_together_and_one_taken_does_not_stop_the_other(show):
    face, contre = (show.a, 1), (show.b, 2)
    await show.put({contre: 200})
    scene = show.scene({face: 200, contre: 0})
    started = time.monotonic()
    task = show.start(scene)
    await until(started, 0.5)
    assert show.out(face)[0] == 200 and 40 < show.out(contre)[0] < 160
    assert went_on(await task)
    assert 0.85 <= time.monotonic() - started <= 1.2

    await show.put({face: 0, contre: 200})
    started = time.monotonic()
    task = show.start(scene)
    await asyncio.sleep(0.5)
    await show.put({contre: 60})  # tout ce périphérique est repris
    assert went_on(await task)
    assert time.monotonic() - started >= 0.85  # la suite n'est pas partie en avance
    assert show.out(face, contre) == [200, 60]

    await show.put({face: 0, contre: 200})
    task = show.start(scene)
    await asyncio.sleep(0.1)
    await show.put({face: 5, contre: 6})
    assert not went_on(await asyncio.wait_for(task, 0.3))


async def test_a_deleted_device_does_not_hold_the_rest(show):
    assert went_on(await show.start(show.scene({(show.a, 1): 200, (999, 1): 50}), 0.1, 0))
    assert show.out((show.a, 1)) == [200]
    assert went_on(await show.start(show.scene({(999, 1): 50}), 0.1, 0))


async def test_a_failing_box_is_an_error_not_a_success(show, monkeypatch):
    def broken(*args):
        raise OSError("boîtier débranché")

    monkeypatch.setattr(dmx, "send_artnet", broken)
    log = await show.start(show.scene({(show.a, 1): 200}), 0.1, 0)
    assert log.steps[0].error == "boîtier débranché" and not went_on(log)


async def test_pan_goes_up_or_down_like_a_number(show):
    show.add(make_fixture("Lyre", show.a, 1, {"pan": 0, "tilt": 1}))
    task = show.start(show.scene({(show.a, 1): 180, (show.a, 2): 20}), up=0, down=0.4)
    await asyncio.sleep(0.15)
    assert show.out((show.a, 1)) == [180] and 40 < show.out((show.a, 2))[0] < 190
    assert went_on(await task)


async def test_blind_loads_the_memory_and_leaves_the_light(show):
    state.enter_blind()
    started = time.monotonic()
    assert went_on(await show.start(show.scene({(show.a, 1): 200, (show.a, 2): 0})))
    assert time.monotonic() - started < 0.2
    assert show.out((show.a, 1), (show.a, 2)) == [0, 200]
    assert state.leave_blind(apply=True) == {show.a: {1: 200, 2: 0}}
    assert state.retouched_entries() == []  # un rappel n'est pas une retouche


@pytest.mark.parametrize("scene_id", [999, None])
async def test_no_memory_is_an_error(show, scene_id):
    log = await show.start(scene_id)
    assert log.steps[0].handle == "error" and "recall_scene_error" in log.context


async def test_stopping_the_flow_from_outside_stops_both_sides(show):
    # Une séquence qu'on arrête ou qu'on met en pause annule la tâche de ses blocs.
    task = show.start(show.scene({(show.a, 1): 200, (show.a, 2): 0}))
    await asyncio.sleep(0.1)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    frozen = show.out((show.a, 1), (show.a, 2))
    assert not _fade_owner
    await asyncio.sleep(0.15)
    assert show.out((show.a, 1), (show.a, 2)) == frozen


def test_a_sequence_resumed_in_the_middle_only_does_what_is_left():
    block = {"type": "recall_scene_up_down", "start": 2.0, "duration": 6.0, "config": {"fade_up": 2, "fade_down": 6}}
    assert sequence_engine._block_config(block, 0.0) == {"fade_up": 2, "fade_down": 6}
    assert sequence_engine._block_config(block, 5.0) == {"fade_up": 0.0, "fade_down": 3.0}
