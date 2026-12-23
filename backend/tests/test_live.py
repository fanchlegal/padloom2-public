import socket

from packs.dmx import state as console_state
import live
from packs.dmx import transport as dmx


def setup_function():
    console_state._selected_fixture_ids.clear()
    console_state._programmer_values.clear()
    console_state._touched.clear()
    live._connection_views.clear()


def _make_dmx_device(client) -> int:
    resp = client.post(
        "/api/devices",
        json={"name": "Univers test", "kind": "dmx_artnet", "config": {"host": "127.0.0.1", "universe": 0}},
    )
    return resp.json()["id"]


def _make_widget_with_dmx_flow(client, device_id: int) -> int:
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {
                "id": "d1",
                "type": "dmx_channels",
                "data": {"device_id": device_id, "channels": [{"channel": 1, "source": "fixed", "value": 200}]},
            },
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "d1"}],
    }
    client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})
    return widget_id


def test_dmx_state_endpoint_reflects_current_buffer(client):
    device_id = _make_dmx_device(client)
    dmx._buffers.pop(device_id, None)  # le buffer est global au process, pas à la DB de test

    assert client.get(f"/api/dmx/devices/{device_id}/state").json() == [0] * 512

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        widget_id = _make_widget_with_dmx_flow(client, device_id)
        client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})
        recv.recvfrom(1024)
    finally:
        recv.close()

    state = client.get(f"/api/dmx/devices/{device_id}/state").json()
    assert state[0] == 200


def test_dmx_state_for_unknown_device_returns_404(client):
    assert client.get("/api/dmx/devices/999/state").status_code == 404


def test_websocket_receives_dmx_state_broadcast_on_real_dmx_send(client):
    device_id = _make_dmx_device(client)

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        widget_id = _make_widget_with_dmx_flow(client, device_id)
        with client.websocket_connect("/ws") as ws:
            client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})
            recv.recvfrom(1024)
            first = ws.receive_json()
            second = ws.receive_json()
    finally:
        recv.close()

    messages = [first, second]
    dmx_message = next(m for m in messages if m["type"] == "dmx_state")
    assert dmx_message["device_id"] == device_id
    assert dmx_message["channels"] == {"1": 200}


def test_websocket_receives_dmx_state_broadcast_in_selection_mode(client):
    device_id = _make_dmx_device(client)
    fixture_id = client.post(
        "/api/entities/fixture",
        json={
            "name": "Proj 1",
            "project_id": 1,
            "data": {"device_id": device_id, "base_channel": 1, "roles": {"red": 0}},
        },
    ).json()["id"]
    console_state.select_fixtures([fixture_id], mode="replace")

    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "d1", "type": "dmx_roles", "data": {"roles": [{"role": "red", "value": 250}]}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "d1"}],
    }
    client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        with client.websocket_connect("/ws") as ws:
            client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})
            recv.recvfrom(1024)
            first = ws.receive_json()
            second = ws.receive_json()
    finally:
        recv.close()

    dmx_message = next(m for m in (first, second) if m["type"] == "dmx_state")
    assert dmx_message["device_id"] == device_id
    assert dmx_message["channels"] == {"1": 250}


def test_websocket_receives_widget_triggered_broadcast_after_trigger(client):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]

    with client.websocket_connect("/ws") as ws:
        client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})
        message = ws.receive_json()

    assert message == {"type": "widget_triggered", "widget_id": widget_id}


async def test_websocket_endpoint_survives_disconnect_during_pending_resync(monkeypatch):
    # BUG-025 : un client qui se déconnecte PENDANT le `to_thread` de
    # `resync_view_leds` fait lever `RuntimeError` (pas `WebSocketDisconnect`)
    # au prochain `receive_text()` — non attrapée, cette exception plantait
    # tout le process (traceback réel observé par François, process relancé
    # par launchd juste après).
    import routers.live as live_router

    class FakeWebSocket:
        async def accept(self):
            pass

        async def receive_text(self):
            raise RuntimeError('WebSocket is not connected. Need to call "accept" first.')

    disconnected = []
    monkeypatch.setattr(live, "disconnect", lambda ws: disconnected.append(ws))

    ws = FakeWebSocket()
    await live_router.websocket_endpoint(ws, session=None)  # ne doit pas lever

    assert disconnected == [ws]


def test_websocket_hello_triggers_led_resync(client, monkeypatch):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    calls = []
    monkeypatch.setattr("packs.midi.led.resync_view_leds", lambda session, vid: calls.append(vid))

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")

    assert calls == [view_id]


def test_websocket_hello_triggers_fader_resync(client, monkeypatch):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    monkeypatch.setattr("packs.midi.led.resync_view_leds", lambda session, vid: None)
    calls = []

    async def fake_resync_fader_values(session, vid):
        calls.append(vid)

    monkeypatch.setattr("packs.midi.dispatch.resync_fader_values", fake_resync_fader_values)

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")

    assert calls == [view_id]


def _wait_for(predicate, client, tries: int = 50) -> None:
    """Rend la main des que `predicate` est vrai, en laissant tourner la boucle du serveur
    entre deux essais (un aller-retour HTTP sur le meme client)."""
    for _ in range(tries):
        if predicate():
            return
        client.get("/api/views?project_id=1")


def test_websocket_hello_led_resync_failure_does_not_break_the_connection(client, monkeypatch):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    other_view_id = client.post("/api/views", json={"name": "Autre"}).json()["id"]
    monkeypatch.setattr(
        "packs.midi.led.resync_view_leds", lambda session, vid: (_ for _ in ()).throw(RuntimeError("boom"))
    )

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        ws.send_json({"type": "hello", "view_id": other_view_id})
        # Deux "hello" d'affilee : un seul aller-retour HTTP ne garantit pas que le second
        # ait ete traite (taches asyncio distinctes) — on attend l'etat, cf. BUG-037.
        _wait_for(lambda: live.active_view_ids() == {other_view_id}, client)
        assert live.active_view_ids() == {other_view_id}


def test_websocket_hello_runs_init_script_once_per_view_activation(client):
    # VIEW-INIT-01 : exécution réelle (pas mockée) — le script tourne dans le même
    # bac à sable que le bloc `script` (pl.dmx.send), vérifiée par un vrai paquet
    # Art-Net reçu, même méthode que les autres tests DMX de ce fichier.
    device_id = _make_dmx_device(client)
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    client.patch(
        f"/api/views/{view_id}",
        json={"init_script": f"await pl.dmx.send({device_id}, {{1: 111}})"},
    )

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "hello", "view_id": view_id})
            recv.recvfrom(1024)
    finally:
        recv.close()

    state = client.get(f"/api/dmx/devices/{device_id}/state").json()
    assert state[0] == 111


def test_websocket_hello_does_not_rerun_init_script_for_second_player_on_same_view(client, monkeypatch):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    client.patch(f"/api/views/{view_id}", json={"init_script": "pass"})
    monkeypatch.setattr("packs.midi.led.resync_view_leds", lambda session, vid: None)
    calls = []

    async def fake_run_init_script(session, view):
        calls.append(view.id)

    monkeypatch.setattr("routers.live.run_init_script", fake_run_init_script)

    with client.websocket_connect("/ws") as ws1, client.websocket_connect("/ws") as ws2:
        ws1.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")
        ws2.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")

    assert calls == [view_id]


def test_init_script_runs_on_opening_not_on_coming_back(client, monkeypatch):
    """BUG-113 : une tablette qui revient d'une coupure ne remet pas la vue à son état de départ, sauf si le
    serveur a redémarré ; rouvrir la page, si."""
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    monkeypatch.setattr("packs.midi.led.resync_view_leds", lambda session, vid: None)
    monkeypatch.setattr("routers.live._started", set())
    calls = []

    async def fake_run_init_script(session, view):
        calls.append(view.id)

    monkeypatch.setattr("routers.live.run_init_script", fake_run_init_script)

    def show(again: bool) -> int:
        with client.websocket_connect("/ws") as ws:
            ws.send_text("{}")  # l'envoi régulier du Player : ignoré
            ws.send_json({"type": "hello", "view_id": view_id, "again": again})
            _wait_for(lambda: view_id in live.active_view_ids(), client)
            client.get("/api/views?project_id=1")
        _wait_for(lambda: view_id not in live.active_view_ids(), client)
        return len(calls)

    assert show(again=True) == 1  # serveur neuf : ce que le script avait posé est perdu
    assert show(again=True) == 1
    assert show(again=False) == 2


def test_websocket_hello_init_script_failure_does_not_break_the_connection(client, monkeypatch):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    client.patch(f"/api/views/{view_id}", json={"init_script": "raise RuntimeError('boom')"})
    monkeypatch.setattr("packs.midi.led.resync_view_leds", lambda session, vid: None)

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")
        assert live.active_view_ids() == {view_id}


def test_websocket_hello_registers_active_view(client):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        ws.send_json({"type": "hello", "view_id": view_id})  # idempotent, pas d'erreur
        # round-trip synchrone pour laisser le serveur traiter les deux "hello"
        # avant l'assertion (même process, mais deux tâches asyncio distinctes).
        other_view_id = client.post("/api/views", json={"name": "Autre"}).json()["id"]
        assert live.active_view_ids() == {view_id}
        assert other_view_id not in live.active_view_ids()


def test_websocket_disconnect_clears_active_view(client):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view_id})
        client.get("/api/views?project_id=1")  # round-trip pour laisser le hello être traite
        assert live.active_view_ids() == {view_id}

    assert live.active_view_ids() == set()


def test_websocket_receives_view_changed_broadcast_when_switch_view_runs(client):
    # Bug réel signalé par François le 11/09/2026 : le bloc switch_view "réussissait"
    # (console_state mis à jour) mais le Player restait affiché sur l'ancienne vue,
    # faute de diffusion — cf. .dev/BUGS.md BUG-004.
    target_view_id = client.post("/api/views", json={"name": "Vue cible"}).json()["id"]
    source_view_id = client.post("/api/views", json={"name": "Vue source"}).json()["id"]
    widget_id = client.post(
        "/api/widgets", json={"view_id": source_view_id, "kind": "pad"}
    ).json()["id"]
    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "sv1", "type": "switch_view", "data": {"target_view_id": target_view_id}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "sv1"}],
    }
    client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})

    with client.websocket_connect("/ws") as ws:
        client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})
        first = ws.receive_json()
        second = ws.receive_json()

    messages = [first, second]
    assert {"type": "view_changed", "view_id": target_view_id} in messages
    # Le flash précède l'exécution du flow (un pad de banque audio ne rend la main qu'à la fin du morceau).
    assert first == {"type": "widget_triggered", "widget_id": widget_id}
