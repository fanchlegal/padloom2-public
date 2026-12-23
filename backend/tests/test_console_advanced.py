from packs.dmx import entities as domain_entities
import asyncio

from packs.dmx import state as console_state
from packs.dmx import submasters
from blocks import run_flow
from models import Device
from factories import make_fixture, make_scene
from packs.dmx import transport as dmx
from packs.dmx.api import DmxApi


def _graph(node_type: str, **data) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "n", "type": node_type, "data": data}],
        "edges": [{"id": "e", "source": "t1", "target": "n"}],
    }


def _setup(db_session, count=2):
    device = Device(name="Console", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    fixtures = [
        make_fixture(name=f"P{i}", device_id=device.id, base_channel=1 + i * 4, roles={"dimmer": 0, "red": 1, "mode": 3})
        for i in range(count)
    ]
    db_session.add_all(fixtures)
    db_session.commit()
    for f in fixtures:
        db_session.refresh(f)
    console_state._selected_fixture_ids.clear()
    console_state._programmer_values.clear()
    console_state._touched.clear()
    console_state._blind = False
    console_state._blind_pending.clear()
    console_state._blind_undo.clear()
    submasters.reset()
    return device, fixtures


def _scene(db_session, name, entries):
    scene = make_scene(name=name, entries=entries)
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)
    return scene


def _channel(device, n):
    return dmx.get_channels(device.id)[n - 1]


async def _fader(db_session, fixtures, value):
    console_state.select_fixtures([f.id for f in fixtures])
    return await run_flow(
        _graph("dmx_roles", roles=[{"role": "dimmer", "source": "v"}]), {"v": value}, db_session
    )


async def test_blind_edits_the_programmer_without_touching_the_output_then_apply_sends_it(db_session):
    device, fixtures = _setup(db_session)
    dmx.set_channels(device.id, {1: 30})

    await run_flow(_graph("blind_enter"), {}, db_session)
    await _fader(db_session, fixtures, 1.0)
    assert _channel(device, 1) == 30  # la sortie n'a pas bougé
    assert {e["value"] for e in console_state.touched_entries()} == {255}  # mais le Programmeur, si

    log = await run_flow(_graph("blind_apply"), {}, db_session)
    assert log.steps[0].handle == "live"
    assert _channel(device, 1) == 255 and _channel(device, 5) == 255 and not console_state.is_blind()


async def test_blind_discard_restores_the_programmer_and_leaves_the_output_alone(db_session):
    device, fixtures = _setup(db_session)
    console_state.set_programmer_value(device.id, 1, 40)  # touché avant le blind : doit le rester

    await run_flow(_graph("blind_enter"), {}, db_session)
    await _fader(db_session, fixtures, 1.0)
    await run_flow(_graph("blind_discard"), {}, db_session)

    assert _channel(device, 1) == 0
    assert console_state.touched_entries() == [{"device_id": device.id, "channel": 1, "value": 40}]


async def test_blind_holds_the_nth_role_fader_too(db_session, monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)
    device, fixtures = _setup(db_session)
    console_state.select_fixtures([f.id for f in fixtures])
    first_role = _graph("dmx_role_index", index=1, source="fixed", value=180)  # le gradateur, canaux 1 et 5

    await run_flow(_graph("blind_enter"), {}, db_session)
    log = await run_flow(first_role, {}, db_session)
    assert log.steps[0].handle == "success"
    assert (_channel(device, 1), _channel(device, 5)) == (0, 0)  # BUG-105 : sortait à 180
    assert {e["value"] for e in console_state.touched_entries()} == {180}

    await run_flow(_graph("blind_apply"), {}, db_session)
    assert (_channel(device, 1), _channel(device, 5)) == (180, 180)
    await run_flow(_graph("dmx_role_index", index=1, source="fixed", value=90), {}, db_session)
    assert _channel(device, 1) == 90  # hors aveugle, il règle toujours la lumière


def _two_universes_prepared_blind(db_session):
    first, _ = _setup(db_session)
    second = Device(name="Salle", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 1})
    db_session.add(second)
    db_session.commit()
    db_session.refresh(second)
    dmx._buffers.pop(second.id, None)
    console_state.enter_blind()
    for device in (first, second):
        console_state.blind_write(device.id, 1, 200)
    return first, second


async def test_blind_apply_fades_every_universe_together(db_session, monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)
    first, second = _two_universes_prepared_blind(db_session)

    task = asyncio.create_task(run_flow(_graph("blind_apply", fade=0.6), {}, db_session))
    together = False
    while not task.done():
        together |= all(0 < _channel(device, 1) < 200 for device in (first, second))
        await asyncio.sleep(0.01)
    assert together  # BUG-106 : le second attendait que le premier soit arrivé
    log = await task
    assert log.steps[0].handle == "live"
    assert (_channel(first, 1), _channel(second, 1)) == (200, 200)


async def test_blind_apply_survives_one_universe_taken_over_or_deleted_but_not_all(db_session, monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)

    async def apply_then_take(*taken) -> bool:
        """Le flow continue-t-il, quand ces univers sont repris en plein fondu ?"""
        graph = _graph("blind_apply", fade=0.4)
        graph["nodes"].append({"id": "after", "type": "clear_touched"})
        graph["edges"].append({"id": "e2", "source": "n", "target": "after", "sourceHandle": "live"})
        task = asyncio.create_task(run_flow(graph, {}, db_session))
        await asyncio.sleep(0.1)
        for device in taken:
            await DmxApi(db_session).send(device.id, {1: 7})
        await asyncio.gather(task, return_exceptions=True)
        return not console_state.touched_entries()

    first, second = _two_universes_prepared_blind(db_session)
    assert await apply_then_take(first)
    assert (_channel(first, 1), _channel(second, 1)) == (7, 200)

    first, second = _two_universes_prepared_blind(db_session)
    assert not await apply_then_take(first, second)

    first, second = _two_universes_prepared_blind(db_session)
    db_session.delete(first)
    db_session.commit()
    assert await apply_then_take()
    assert _channel(second, 1) == 200


async def test_the_nth_role_fader_fades_every_universe_together(db_session, monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)
    first, fixtures = _setup(db_session, count=1)
    second = Device(name="Salle", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 1})
    db_session.add(second)
    db_session.commit()
    db_session.refresh(second)
    other = make_fixture(name="Q", device_id=second.id, base_channel=1, roles={"dimmer": 0})
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    console_state.select_fixtures([fixtures[0].id, other.id])

    async def fade_then_take(*taken):
        for device in (first, second):
            await DmxApi(db_session).send(device.id, {1: 0})
        graph = _graph("dmx_role_index", index=1, source="fixed", value=200, fade=0.4)
        graph["nodes"].append({"id": "after", "type": "clear_touched"})
        graph["edges"].append({"id": "e2", "source": "n", "target": "after", "sourceHandle": "success"})
        task = asyncio.create_task(run_flow(graph, {}, db_session))
        together = False
        while not task.done() and not together:
            together = all(0 < _channel(device, 1) < 200 for device in (first, second))
            await asyncio.sleep(0.01)
        assert together  # BUG-114 : le second attendait que le premier soit arrivé
        for device in taken:
            await DmxApi(db_session).send(device.id, {1: 7})
        await asyncio.gather(task, return_exceptions=True)
        went_on = not console_state.touched_entries()
        return went_on, _channel(first, 1), _channel(second, 1)

    assert await fade_then_take() == (True, 200, 200)
    assert await fade_then_take(first) == (True, 7, 200)  # un univers repris n'arrête pas la suite
    assert await fade_then_take(first, second) == (False, 7, 7)

    console_state.clear_touched()
    db_session.delete(first)
    db_session.commit()
    log = await run_flow(_graph("dmx_role_index", index=1, source="fixed", value=90), {}, db_session)
    assert log.steps[0].handle == "error" and "introuvable" in log.context["dmx_role_index_error"]
    assert _channel(second, 1) == 90  # le périphérique restant est réglé quand même


async def test_recall_scene_in_blind_loads_the_programmer_and_a_scene_can_be_recorded_from_it(db_session):
    device, _ = _setup(db_session)
    scene = _scene(db_session, "Bleu", [{"device_id": device.id, "channel": 2, "value": 180}])

    await run_flow(_graph("blind_enter"), {}, db_session)
    await run_flow(_graph("recall_scene", scene_id=scene.id), {}, db_session)
    assert _channel(device, 2) == 0
    log = await run_flow(_graph("record_scene", name="Copie"), {}, db_session)

    assert log.steps[0].handle == "success"
    # id relu du contexte : les entités partagent une table, les numéros ne sont plus
    # prévisibles par sorte.
    recorded = domain_entities.scene(db_session, log.context["recorded_scene_id"])
    assert [e["value"] for e in recorded.entries] == [180]


async def test_highlight_lights_the_selection_then_gives_the_previous_light_back(db_session):
    device, fixtures = _setup(db_session, count=3)
    dmx.set_channels(device.id, {1: 20})
    console_state.select_fixtures([fixtures[0].id, fixtures[2].id])

    log = await run_flow(_graph("highlight", action="on"), {}, db_session)
    await asyncio.sleep(0.15)
    assert log.steps[0].handle == "success"
    assert [_channel(device, c) for c in (1, 2, 5, 9, 10)] == [255, 255, 0, 255, 255]  # P1 (non sélectionné) éteint
    assert _channel(device, 4) == 0  # le canal « mode » n'est pas touché

    await run_flow(_graph("highlight", action="off"), {}, db_session)
    assert [_channel(device, c) for c in (1, 2, 9)] == [20, 0, 0]


async def test_highlight_without_selection_is_an_error(db_session):
    _setup(db_session)
    log = await run_flow(_graph("highlight", action="on"), {}, db_session)
    assert log.steps[0].handle == "error"


async def test_submaster_scales_intensity_channels_only(db_session):
    device, _ = _setup(db_session)
    scene = _scene(
        db_session,
        "Look",
        [
            {"device_id": device.id, "channel": 1, "value": 200},  # dimmer
            {"device_id": device.id, "channel": 2, "value": 100},  # red
            {"device_id": device.id, "channel": 4, "value": 60},  # mode : pas mis à l'échelle
        ],
    )
    log = await run_flow(_graph("submaster", scene_id=scene.id), {"v": 0.5}, db_session)

    assert log.steps[0].handle == "success"
    assert [_channel(device, c) for c in (1, 2, 4)] == [100, 50, 60]

    await run_flow(_graph("submaster", scene_id=scene.id), {"v": 0.0}, db_session)
    assert [_channel(device, c) for c in (1, 2, 4)] == [0, 0, 60]  # le mode reste où il est


async def test_two_submasters_mix_by_highest_value(db_session):
    device, _ = _setup(db_session)
    red = _scene(db_session, "Rouge", [{"device_id": device.id, "channel": 2, "value": 255}, {"device_id": device.id, "channel": 3, "value": 0}])
    blue = _scene(db_session, "Bleu", [{"device_id": device.id, "channel": 3, "value": 255}, {"device_id": device.id, "channel": 2, "value": 0}])

    await run_flow(_graph("submaster", scene_id=red.id), {"v": 1.0}, db_session)
    await run_flow(_graph("submaster", scene_id=blue.id), {"v": 1.0}, db_session)
    assert (_channel(device, 2), _channel(device, 3)) == (255, 255)  # mélange, pas écrasement

    await run_flow(_graph("submaster", scene_id=blue.id), {"v": 0.0}, db_session)
    assert (_channel(device, 2), _channel(device, 3)) == (255, 0)  # le rouge, lui, est toujours à 100 %


async def test_submaster_unknown_scene_is_an_error_and_panic_resets_levels(db_session):
    device, _ = _setup(db_session)
    log = await run_flow(_graph("submaster", scene_id=999), {"v": 1.0}, db_session)
    assert log.steps[0].handle == "error"

    scene = _scene(db_session, "S", [{"device_id": device.id, "channel": 1, "value": 100}])
    await run_flow(_graph("submaster", scene_id=scene.id), {"v": 1.0}, db_session)
    assert submasters.levels() == {scene.id: 1.0}
    await run_flow({"nodes": [{"id": "t1", "type": "trigger"}, {"id": "p", "type": "panic"}], "edges": [{"id": "e", "source": "t1", "target": "p"}]}, {}, db_session)
    assert submasters.levels() == {}


