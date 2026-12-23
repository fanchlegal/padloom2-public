"""Reprise douce : un fader physique partagé entre deux vues ne fait pas sauter ce qu'il commande."""

import asyncio
import json

import mido
import pytest

import live
import runtime_state
from blocks import run_flow
from factories import make_binding
from models import BlockFlow, Device, View, Widget
from packs.dmx import grand_master, submasters
from packs.midi import dispatch as midi_dispatch
from packs.osc import input as osc_input

PORT = "Fake Port"
FLOW = {
    "nodes": [
        {"id": "t", "type": "trigger", "data": {}},
        {"id": "r", "type": "soft_takeover", "data": {}},
        {"id": "s", "type": "script", "data": {"code": "pl.state.set('sortie', ctx['v'], scope='widget')"}},
    ],
    "edges": [
        {"id": "e1", "source": "t", "target": "r"},
        {"id": "e2", "source": "r", "sourceHandle": "passed", "target": "s"},
    ],
}


@pytest.fixture(autouse=True)
def propre(monkeypatch):
    runtime_state._store.clear()
    live._connection_views.clear()
    midi_dispatch._learn_waiters.clear()
    midi_dispatch._positions.clear()
    midi_dispatch._last_known_cc_value.clear()
    osc_input._positions.clear()
    yield
    runtime_state._store.clear()
    live._connection_views.clear()
    grand_master.reset()
    submasters.reset()


@pytest.fixture
def messages(monkeypatch):
    recus = []

    async def broadcast(message):
        recus.append(message)

    monkeypatch.setattr(live, "broadcast", broadcast)
    return recus


def _montre(*vues: int) -> None:
    live._connection_views.clear()
    live._connection_views.update({object(): vue for vue in vues})


def _regie(session, vues=("A", "B")) -> list[Widget]:
    """Un fader par vue, tous liés au même CC 7."""
    midi_dispatch.configure(asyncio.get_running_loop(), engine=session.get_bind())
    device = Device(name="Contrôleur", kind="midi", config={"port_name": PORT})
    session.add(device)
    session.commit()
    faders = []
    for nom in vues:
        vue = View(name=nom)
        session.add(vue)
        session.commit()
        widget = Widget(view_id=vue.id, kind="slider")
        session.add(widget)
        session.commit()
        cc = {"device_id": device.id, "message": "control_change", "controller": 7, "channel": 0}
        session.add(make_binding(widget.id, cc))
        session.add(BlockFlow(widget_id=widget.id, graph_data=FLOW))
        session.commit()
        faders.append(widget)
    return faders


async def _fader(*positions: int) -> None:
    for value in positions:
        await midi_dispatch._handle(PORT, mido.Message("control_change", control=7, value=value))


def _sortie(widget) -> int | None:
    v = runtime_state.get("sortie", None, "widget", widget.id)
    return None if v is None else round(v * 127)


async def test_apres_un_changement_de_vue_le_fader_rejoint_avant_de_commander(db_session):
    a, b = _regie(db_session)
    _montre(a.view_id)
    await _fader(100)
    _montre(b.view_id)
    await _fader(60, 20)
    assert (_sortie(a), _sortie(b)) == (100, 20)
    _montre(a.view_id)
    await _fader(25, 60, 90)
    assert _sortie(a) == 100  # retenu
    await _fader(110)  # croisé sans passer dessus
    assert _sortie(a) == 110
    await _fader(30)
    assert _sortie(a) == 30  # repris : plus rien n'est retenu


async def test_un_geste_rapide_sans_changement_de_vue_passe_toujours(db_session):
    a, b = _regie(db_session)
    _montre(a.view_id)
    for value in (0, 127, 3, 90, 0):
        await _fader(value)
        assert _sortie(a) == value
    # Une seconde tablette qui ouvre ou ferme une autre vue en plein geste n'y change rien.
    _montre(a.view_id, b.view_id)
    await _fader(127)
    _montre(a.view_id)
    await _fader(5)
    assert _sortie(a) == 5


async def test_un_mouvement_fait_dans_une_vue_sans_ce_fader_compte(db_session):
    [a] = _regie(db_session, ("A",))
    vide = View(name="Vide")
    db_session.add(vide)
    db_session.commit()
    _montre(a.view_id)
    await _fader(100)
    _montre(vide.id)
    await _fader(10)
    _montre(a.view_id)
    await _fader(12)
    assert _sortie(a) == 100


async def test_fader_deja_a_la_bonne_hauteur(db_session):
    a, b = _regie(db_session)
    _montre(a.view_id)
    await _fader(100)
    _montre(b.view_id)
    await _fader(20, 100)
    _montre(a.view_id)
    await _fader(70)
    assert _sortie(a) == 70


async def test_un_doigt_passe_et_change_la_valeur_a_rejoindre(db_session):
    [a] = _regie(db_session, ("A",))
    _montre(a.view_id)
    await _fader(20)
    await run_flow(FLOW, {"v": 100 / 127, "widget_id": a.id, "trigger_source": "http"}, db_session)
    assert _sortie(a) == 100
    await _fader(30)
    assert _sortie(a) == 100
    await _fader(105)
    assert _sortie(a) == 105


async def test_premier_geste_et_controleur_rebranche(db_session):
    a, _b = _regie(db_session)
    _montre(a.view_id)
    await _fader(64)
    assert _sortie(a) == 64  # rien de connu : ça passe
    midi_dispatch._reinitialize_hardware(PORT)  # débranché, bougé à la main, rebranché
    await _fader(10)
    assert _sortie(a) == 64
    await _fader(66)
    assert _sortie(a) == 66


async def test_un_fader_use_qui_ne_va_pas_au_bout_rejoint_quand_meme(db_session):
    [a] = _regie(db_session, ("A",))
    _montre(a.view_id)
    await run_flow(FLOW, {"v": 1.0, "widget_id": a.id}, db_session)
    await _fader(50, 125)
    assert _sortie(a) == 125


async def test_l_ecran_reste_sur_la_valeur_en_place_et_montre_ou_est_le_fader(db_session, messages):
    [a] = _regie(db_session, ("A",))
    _montre(a.view_id)
    await run_flow(FLOW, {"v": 0.8, "widget_id": a.id}, db_session)
    messages.clear()
    await _fader(0)
    assert [m["v"] for m in messages if m["type"] == "widget_value"] == [0.8]
    assert [m["payload"] for m in messages if m["type"] == "widget_command"] == [{"v": 0.0}]
    messages.clear()
    await _fader(127, 126)
    assert [m["v"] for m in messages if m["type"] == "widget_value"] == [1.0, 126 / 127]
    assert [m["payload"] for m in messages if m["type"] == "widget_command"] == [{"v": None}]  # une seule fois


async def test_osc_retenu_de_la_meme_facon(db_session, messages, monkeypatch):
    monkeypatch.setattr(osc_input, "_engine", db_session.get_bind())
    vues = [View(name="A"), View(name="B")]
    db_session.add_all(vues)
    db_session.commit()
    flow = json.loads(json.dumps(FLOW))
    flow["nodes"][0]["data"]["osc_address"] = "/fader/1"
    faders = [Widget(view_id=vue.id, kind="slider") for vue in vues]
    db_session.add_all(faders)
    db_session.commit()
    db_session.add_all(BlockFlow(widget_id=w.id, graph_data=flow) for w in faders)
    db_session.commit()
    osc_input.invalidate()
    _montre(vues[0].id)
    await osc_input._run("/fader/1", [0.8])
    _montre(vues[1].id)
    await osc_input._run("/fader/1", [0.1])
    _montre(vues[0].id)
    messages.clear()
    await osc_input._run("/fader/1", [0.2])
    assert [m["v"] for m in messages if m["type"] == "widget_value"] == [0.8]
    await osc_input._run("/fader/1", [0.9])
    assert runtime_state.get("sortie", None, "widget", faders[0].id) == 0.9
    osc_input.invalidate()


async def test_un_pad_et_une_sequence_passent(db_session):
    for ctx in ({"widget_id": 1}, {"widget_id": 1, "v": 1.0, "trigger_source": "midi"}, {"v": 0.2, "previous_v": 0.9}):
        log = await run_flow({**FLOW, "nodes": FLOW["nodes"][:2]}, ctx, db_session)
        assert [s.handle for s in log.steps] == ["passed"]


def test_a_l_ouverture_le_fader_montre_la_valeur_a_rejoindre(client):
    """Le général derrière la reprise : son vrai niveau s'affiche, et c'est lui qu'il faut rejoindre."""

    def post(path, body):
        reponse = client.post(path, json=body)
        assert reponse.status_code == 201, reponse.text
        return reponse.json()["id"]

    vue = post("/api/views", {"name": "Régie", "project_id": 1})
    ids = []
    for suite in ({"type": "grand_master", "data": {"source": "v"}}, FLOW["nodes"][2]):
        widget = post("/api/widgets", {"view_id": vue, "kind": "slider", "layout": {"col": 0, "row": 0}, "style": {}})
        graph = {**FLOW, "nodes": [*FLOW["nodes"][:2], {**suite, "id": "s"}]}
        client.put(f"/api/widgets/{widget}/block-flow", json={"graph_data": graph})
        ids.append(widget)
    general, autre = ids
    client.post(f"/api/widgets/{autre}/trigger", json={"context": {"v": 0.3}})
    grand_master.reset()

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": vue})
        vus = {}
        while len(vus) < 2:
            message = json.loads(ws.receive_text())
            if message["type"] == "widget_value":
                assert message["from_block"]
                vus[message["widget_id"]] = message["v"]
    assert vus == {general: 1.0, autre: 0.3}
    assert runtime_state.get("fader_value", None, "widget", general) == 1.0
