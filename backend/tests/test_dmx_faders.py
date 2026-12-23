"""Les faders de général et de submaster montrent le niveau réel, pas leur mi-course."""

import asyncio
import json
import threading
from types import SimpleNamespace

import pytest

import live
import runtime_state
from packs.dmx import entities as dmx_entities, faders as dmx_faders, grand_master, submasters
from packs.midi import dispatch as midi_dispatch, led


@pytest.fixture(autouse=True)
def _niveaux():
    grand_master.reset()
    submasters.reset()
    yield
    grand_master.reset()
    submasters.reset()


def _post(client, path, body):
    resp = client.post(path, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _widget(client, view, *blocs, kind="slider", chaine=False):
    widget = _post(client, "/api/widgets", {"view_id": view, "kind": kind, "layout": {"col": 0, "row": 0}, "style": {}})
    nodes = [{"id": "t", "type": "trigger", "data": {}}]
    edges = []
    for i, (kind_, data) in enumerate(blocs):
        nodes.append({"id": f"b{i}", "type": kind_, "data": data})
        edges.append({"id": f"e{i}", "source": f"b{i - 1}" if chaine and i else "t", "target": f"b{i}"})
    client.put(f"/api/widgets/{widget}/block-flow", json={"graph_data": {"nodes": nodes, "edges": edges}})
    return widget


def _valeurs(ws, attendues: int) -> dict[int, float]:
    vues = {}
    while len(vues) < attendues:
        message = json.loads(ws.receive_text())
        if message["type"] == "widget_value" and message.get("from_block"):
            vues[message["widget_id"]] = message["v"]
    return vues


def _regie(client):
    view = _post(client, "/api/views", {"name": "Régie", "project_id": 1})
    device = _post(client, "/api/devices", {"name": "D", "kind": "dmx_artnet", "config": {"host": "127.0.0.1"}, "project_id": 1})
    scene = _post(client, "/api/entities/scene", {"name": "Bleu", "project_id": 1, "data": {"entries": [{"device_id": device, "channel": 1, "value": 200}]}})
    return view, scene


def test_a_l_ouverture_le_fader_prend_le_niveau_reel(client):
    view, scene = _regie(client)
    general = _widget(client, view, ("grand_master", {"source": "v"}))
    sub = _widget(client, view, ("submaster", {"scene_id": scene, "source": "v"}))
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view})
        assert _valeurs(ws, 2) == {general: 1.0, sub: 0.0}
    client.post(f"/api/widgets/{general}/trigger", json={"context": {"v": 0.3}})
    client.post(f"/api/widgets/{sub}/trigger", json={"context": {"v": 0.8}})
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view})
        assert _valeurs(ws, 2) == {general: 0.3, sub: 0.8}


def test_un_niveau_change_par_un_pad_ou_un_panic_deplace_le_fader(client):
    view, scene = _regie(client)
    general = _widget(client, view, ("grand_master", {"source": "v"}))
    fader = _widget(client, view, ("submaster_slot", {"slot": 1, "source": "v"}))
    moitie = _widget(client, view, ("grand_master", {"source": "fixed", "level": 40}), kind="pad")
    donner = _widget(client, view, ("assign_scene", {"scene_id": scene, "slot": 1}), kind="pad")
    flash = _widget(client, view, ("submaster_slot", {"slot": 1, "source": "fixed", "level": 100}), kind="pad")
    panic = _widget(client, view, ("panic", {}), kind="pad")
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view})
        assert _valeurs(ws, 1) == {general: 1.0}  # aucune mémoire donnée : le fader 1 ne règle rien
        for pad, attendu in [
            (moitie, {general: 0.4}),
            (donner, {general: 0.4, fader: 0.0}),
            (flash, {general: 0.4, fader: 1.0}),
            (panic, {general: 1.0}),
        ]:
            client.post(f"/api/widgets/{pad}/trigger", json={"context": {}})
            assert _valeurs(ws, len(attendu)) == attendu


def test_rien_quand_le_niveau_ne_se_deduit_pas(client):
    from packs.dmx import faders

    view, scene = _regie(client)
    _widget(client, view, ("script", {"code": ""}), ("grand_master", {"source": "v"}), chaine=True)
    _widget(client, view, ("grand_master", {"source": "v"}), ("submaster", {"scene_id": scene, "source": "v"}))
    _widget(client, view, ("grand_master", {"source": "fixed", "level": 50}), kind="pad")
    import db
    from main import app

    session = next(app.dependency_overrides[db.get_session]())
    assert faders.positions(session, {view}) == {}
    assert faders.positions(session, set()) == {}


@pytest.mark.parametrize("nom", ["packs.base", "packs.dmx", "packs.midi", "packs.radio"])
async def test_l_ouverture_d_une_vue_ecrit_aux_ecrans_depuis_le_fil_du_serveur(nom, monkeypatch):
    """BUG-129 : d'un autre fil, les messages compressés en même temps arrivaient illisibles."""
    pack = pytest.importorskip(nom)  # `radio` n'est pas dans la version publique
    fils = []

    async def ecrire(*_args) -> None:
        fils.append(threading.current_thread())

    reprise = SimpleNamespace(widget_id=1, graph_data={"nodes": [{"type": "soft_takeover"}]})
    flux = [reprise] if nom == "packs.base" else []
    session = SimpleNamespace(exec=lambda _requete: SimpleNamespace(all=lambda: flux))
    monkeypatch.setattr(runtime_state, "get", lambda *_args: 0.5)
    monkeypatch.setattr(live, "broadcast", ecrire)
    monkeypatch.setattr(dmx_faders, "show", ecrire)
    monkeypatch.setattr(dmx_entities, "fixtures", lambda *_args: [])
    monkeypatch.setattr(midi_dispatch, "resync_fader_values", ecrire)
    monkeypatch.setattr(led, "resync_view_leds", lambda *_args: None)
    monkeypatch.setattr(pack, "_resync_view", ecrire, raising=False)
    monkeypatch.setattr(pack, "_loop", asyncio.get_running_loop(), raising=False)
    monkeypatch.setattr(midi_dispatch, "_loop", asyncio.get_running_loop())
    await asyncio.to_thread(pack._on_view_shown, session, 1)
    assert fils == [threading.current_thread()]
