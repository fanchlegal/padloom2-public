from packs.dmx import entities as domain_entities
import asyncio

from packs.dmx import state as console_state
from packs.dmx import submasters
from blocks import run_flow
from models import Device
from factories import make_fixture, make_scene
from packs.dmx import transport as dmx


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


