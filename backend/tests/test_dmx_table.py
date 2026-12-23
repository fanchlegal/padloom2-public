"""La page « Table lumière » (TABLE-01) : ce qu'elle envoie, ce qu'elle rend, ce qu'elle laisse aux autres."""

import asyncio

import pytest
from starlette.websockets import WebSocketDisconnect

from blocks import run_flow
from blocks.pl import Pl
from factories import make_fixture, make_scene
from models import Device
from packs.dmx import _panic, effects, grand_master, state, table
from packs.dmx import transport as dmx
from packs.dmx.api import _fade_owner
from packs.verrou import guard


@pytest.fixture(autouse=True)
def _clean():
    def reset():
        grand_master.reset()
        table._before.clear()
        _fade_owner.clear()
        state._touched.clear()
        state._programmer_values.clear()
        state.leave_blind(apply=False)
        dmx._buffers.clear()
        dmx._artnet_targets.clear()

    reset()
    yield
    reset()


def _add(session, row):
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _device(session, name="Table") -> Device:
    return _add(session, Device(name=name, kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0}))


def _out(device_id, *channels):
    return [dmx.get_channels(device_id)[c - 1] for c in channels]


async def test_move_then_give_back(db_session):
    device = _device(db_session)
    await Pl(db_session, fire=None).dmx.send(device.id, {1: 80})

    await table.move(db_session, device.id, {1: 200})
    await table.move(db_session, device.id, {1: 255, 2: 40})  # la valeur d'avant reste la première
    assert _out(device.id, 1, 2) == [255, 40]
    assert table.held() == {device.id: {1: 80, 2: 0}}

    await table.give_back(db_session, device.id)
    assert _out(device.id, 1, 2) == [80, 0]
    assert table.held() == {}


async def test_giving_back_leaves_what_others_took_since(db_session):
    device = _device(db_session)
    await table.move(db_session, device.id, {1: 200, 2: 200})
    scene = _add(db_session, make_scene("Bleu", [{"device_id": device.id, "channel": 1, "value": 200}]))
    await run_flow(
        {"nodes": [{"id": "t", "type": "trigger"}, {"id": "r", "type": "recall_scene", "data": {"scene_id": scene.id}}],
         "edges": [{"id": "e", "source": "t", "target": "r"}]},
        {}, db_session,
    )
    # La mémoire a envoyé la même valeur que la table : ce canal est pourtant à elle maintenant.
    assert table.held() == {device.id: {2: 0}}
    await table.give_back(db_session, device.id)
    assert _out(device.id, 1, 2) == [200, 0]

    # Repris puis rebougé ici : la valeur d'avant est celle de la mémoire, pas la toute première.
    await table.move(db_session, device.id, {1: 10})
    assert table.held() == {device.id: {1: 200}}


async def test_only_the_shown_device_is_given_back(db_session):
    a, b = _device(db_session, "A"), _device(db_session, "B")
    await table.move(db_session, a.id, {1: 100})
    await table.move(db_session, b.id, {1: 100})
    await table.give_back(db_session, a.id)
    assert (_out(a.id, 1), _out(b.id, 1)) == ([0], [100])
    assert table.held() == {b.id: {1: 0}}


async def test_general_scales_the_output_and_does_not_lose_the_way_back(db_session):
    device = _device(db_session)
    _add(db_session, make_fixture("Lyre", device.id, 1, {"dimmer": 0, "pan": 1}))
    pl = Pl(db_session, fire=None)
    await pl.dmx.send(device.id, {1: 100})
    await table.move(db_session, device.id, {1: 200, 2: 200})
    await grand_master.set_level(pl, 0.5)

    snapshot = table.snapshot(device.id)
    assert snapshot["sortie"][:2] == [100, 200]  # le pan n'est pas de la lumière
    assert snapshot["demande"][:2] == [200, 200]
    assert snapshot["general"] == 0.5
    assert snapshot["tenus"] == {str(device.id): [1, 2]}

    await table.give_back(db_session, device.id)
    assert _out(device.id, 1, 2) == [50, 0]
    await grand_master.set_level(pl, 1)
    assert _out(device.id, 1) == [100]


async def test_moving_the_general_does_not_stop_a_fade_nor_an_effect(db_session):
    # BUG-101 : le général reprenait la main sur tous les canaux du périphérique.
    device = _device(db_session)
    pl = Pl(db_session, fire=None)
    await effects.start("e", [(device.id, 2)], bind=db_session.get_bind(), shape="hold", hi=200)
    fade = asyncio.create_task(pl.dmx.send(device.id, {1: 200}, fade=0.3))
    await asyncio.sleep(0.1)
    await grand_master.set_level(pl, 0.5)
    await fade
    assert _out(device.id, 1, 2) == [100, 100]
    assert "e" in effects._running
    await effects.stop_all()


async def test_general_forgets_a_deleted_device(db_session):
    device = _device(db_session)
    pl = Pl(db_session, fire=None)
    device_id = device.id
    await pl.dmx.send(device_id, {1: 100})
    db_session.delete(device)
    db_session.commit()
    await grand_master.set_level(pl, 0.5)
    assert grand_master.requested(device_id) == {}


async def test_takes_a_channel_from_a_running_fade_and_effect(db_session):
    device = _device(db_session)
    pl = Pl(db_session, fire=None)
    await effects.start("e", [(device.id, 3), (device.id, 4)], bind=db_session.get_bind(), shape="hold", hi=200)
    fade = asyncio.create_task(pl.dmx.send(device.id, {1: 200, 2: 200}, fade=0.3))
    await asyncio.sleep(0.1)
    await table.move(db_session, device.id, {1: 7, 3: 7})
    await fade
    assert _out(device.id, 1, 2, 3, 4) == [7, 200, 7, 200]  # les autres canaux vont au bout
    await effects.stop_all()
    assert _out(device.id, 3, 4) == [7, 0]  # l'effet ne rend que ce qu'il tenait encore
    # La fin du fondu et le niveau d'avant l'effet, pas les valeurs de passage.
    await table.give_back(db_session, device.id)
    assert _out(device.id, 1, 3) == [200, 0]


async def test_an_effect_that_keeps_its_last_value_gives_back_the_one_it_had(db_session):
    device = _device(db_session)
    bind = db_session.get_bind()
    await effects.start("e", [(device.id, 1)], bind=bind, shape="hold", hi=90, restore=False)
    await asyncio.sleep(0.1)
    await table.move(db_session, device.id, {1: 7})
    await table.give_back(db_session, device.id)
    assert _out(device.id, 1) == [90]
    await effects.stop_all()


async def test_an_effect_started_under_a_lowered_general_gives_the_light_back(db_session):
    # BUG-102 : il retenait la valeur déjà atténuée, et la rendait atténuée une seconde fois.
    device = _device(db_session)
    pl = Pl(db_session, fire=None)
    await pl.dmx.send(device.id, {1: 200})
    await grand_master.set_level(pl, 0.5)
    await effects.start("e", [(device.id, 1)], bind=db_session.get_bind(), shape="hold", hi=20)
    await asyncio.sleep(0.1)
    await effects.stop_all()
    assert _out(device.id, 1) == [100]


async def test_a_fade_started_later_leaves_from_the_table_value(db_session):
    device = _device(db_session)
    await table.move(db_session, device.id, {1: 200})
    fade = asyncio.create_task(Pl(db_session, fire=None).dmx.send(device.id, {1: 0}, fade=0.3))
    await asyncio.sleep(0.05)
    assert _out(device.id, 1)[0] > 100
    assert table.held() == {}
    await fade
    assert _out(device.id, 1) == [0]


async def test_panic_blacks_out_and_leaves_nothing_to_give_back(db_session):
    device = _device(db_session)
    await Pl(db_session, fire=None).dmx.send(device.id, {1: 80})
    await table.move(db_session, device.id, {1: 200})
    await _panic(db_session)
    await table.give_back(db_session, device.id)
    assert _out(device.id, 1) == [0]


async def test_sends_in_blind_mode_and_touches_nothing(db_session):
    device = _device(db_session)
    state.enter_blind()
    state.blind_write(device.id, 1, 150)
    await table.move(db_session, device.id, {1: 200, 2: 200})
    assert _out(device.id, 1, 2) == [200, 200]
    assert table.snapshot(device.id)["aveugle"] is True
    # Ce qui était préparé en aveugle, et ce que capturera une mémoire, n'a pas bougé.
    assert state.touched_entries() == [{"device_id": device.id, "channel": 1, "value": 150}]
    assert state.leave_blind(apply=True) == {device.id: {1: 150}}


# --- la liaison ---


def _until(ws, ok, tries=100):
    for _ in range(tries):
        message = ws.receive_json()
        if ok(message):
            return message
    raise AssertionError("état attendu jamais reçu")


def _api_device(client) -> int:
    body = {"name": "Univers", "kind": "dmx_artnet", "config": {"host": "127.0.0.1", "universe": 0}}
    return client.post("/api/devices", json=body).json()["id"]


def test_socket_moves_confirms_gives_back_and_survives_closing(client):
    device_id = _api_device(client)
    with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:
        first = ws.receive_json()
        assert first["sortie"] == first["demande"] == [0] * 512
        assert (first["recu"], first["erreur"], first["tenus"]) == (0, "", {})
        ws.send_json({"n": 1, "canaux": {"512": 255}})
        assert _until(ws, lambda m: m["recu"] == 1)["sortie"][511] == 255

    assert _out(device_id, 512) == [255]  # page fermée : la lumière ne bouge pas
    with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:
        assert ws.receive_json()["tenus"] == {str(device_id): [512]}
        ws.send_json({"n": 1, "canaux": {"3": 9}, "rendre": True})
        state_after = _until(ws, lambda m: m["recu"] == 1)
        assert state_after["tenus"] == {} and state_after["sortie"] == [0] * 512


@pytest.mark.parametrize("order", ['{"n":1,"canaux":{"513":1}}', '{"n":1,"canaux":{"0":1}}',
                                   '{"n":1,"canaux":{"1":256}}', '{"n":1,"canaux":{"1":-1}}', "pas du json"])
def test_socket_refuses_a_bad_order_and_goes_on(client, order):
    device_id = _api_device(client)
    with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:
        ws.send_text(order)
        _until(ws, lambda m: m["erreur"])
        assert dmx.get_channels(device_id) == [0] * 512
        ws.send_json({"n": 2, "canaux": {"1": 5}})
        assert _until(ws, lambda m: m["recu"] == 2)["erreur"] == ""


def test_socket_says_when_nothing_can_be_sent(client):
    device_id = _api_device(client)
    with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:
        client.delete(f"/api/devices/{device_id}")
        ws.send_json({"n": 1, "canaux": {"1": 5}})
        assert "n'existe plus" in _until(ws, lambda m: m["recu"] == 1)["erreur"]


def test_socket_refuses_what_is_not_dmx(client):
    osc = client.post("/api/devices", json={"name": "O", "kind": "osc", "config": {"host": "127.0.0.1", "port": 9}})
    for device_id in (osc.json()["id"], 9999):
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/ws/dmx/table/{device_id}"):
                pass


def test_works_while_the_show_is_locked(client):
    device_id = _api_device(client)
    guard.set_locked(True)
    try:
        assert client.post("/api/devices", json={}).status_code == 423
        with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:
            ws.send_json({"n": 1, "canaux": {"1": 50}})
            assert _until(ws, lambda m: m["recu"] == 1)["sortie"][0] == 50
    finally:
        guard.set_locked(False)
