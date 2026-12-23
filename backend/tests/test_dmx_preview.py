"""La page « Mémoires » : l'essai sur les projecteurs, ce qu'il rend, et la logique de la page
(`packs/dmx/pages/memoires/memory.test.mjs`, que ce fichier lance)."""

import shutil
import subprocess
import time
from pathlib import Path

import pytest

from blocks.pl import Pl
from factories import make_fixture
from models import Device
from packs.dmx import entities, grand_master, preview, state, table
from packs.dmx import transport as dmx
from packs.dmx.api import _fade_owner

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _clean():
    def reset():
        grand_master.reset()
        table._before.clear()
        _fade_owner.clear()
        state._touched.clear()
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


def _device(session) -> int:
    return _add(session, Device(name="A", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})).id


def _out(device_id, *channels):
    return [dmx.get_channels(device_id)[c - 1] for c in channels]


async def test_show_then_give_everything_back(db_session):
    d = _device(db_session)
    await Pl(db_session, fire=None).dmx.send(d, {1: 80, 3: 30})
    state._touched.clear()
    p = preview.Preview()
    await p.show(db_session, {(d, 1): 200, (d, 2): 40})
    await p.show(db_session, {(d, 1): 255, (d, 2): 40})
    assert _out(d, 1, 2, 3) == [255, 40, 30]
    assert not state._touched  # un essai n'entre dans aucune mémoire
    await p.show(db_session, {(d, 1): 255})  # retiré de la mémoire : il retrouve sa lumière tout de suite
    assert _out(d, 1, 2) == [255, 0]
    await p.show(db_session, {})
    assert _out(d, 1, 2, 3) == [80, 0, 30]
    assert _fade_owner == {}


async def test_a_pad_keeps_what_it_took(db_session):
    d = _device(db_session)
    p = preview.Preview()
    await p.show(db_session, {(d, 1): 200, (d, 2): 200})
    await Pl(db_session, fire=None).dmx.send(d, {1: 10})
    await p.show(db_session, {(d, 1): 200, (d, 2): 90})  # on règle l'autre projecteur
    assert _out(d, 1, 2) == [10, 90]
    await p.show(db_session, {})
    assert _out(d, 1, 2) == [10, 0]


async def test_two_previews_and_the_table_give_back_the_first_light(db_session):
    d = _device(db_session)
    await Pl(db_session, fire=None).dmx.send(d, {1: 80})
    a, b = preview.Preview(), preview.Preview()
    await a.show(db_session, {(d, 1): 200})
    await b.show(db_session, {(d, 1): 150})
    await a.show(db_session, {})
    assert _out(d, 1) == [150]
    await table.move(db_session, d, {1: 5})
    await b.show(db_session, {})
    assert _out(d, 1) == [5]
    await table.give_back(db_session, d)
    assert _out(d, 1) == [80]


async def test_a_deleted_device_does_not_stop_the_others(db_session):
    d = _device(db_session)
    await preview.Preview().show(db_session, {(999, 1): 10, (d, 1): 60})
    assert _out(d, 1) == [60]


def _api_device(client) -> int:
    body = {"name": "Univers", "kind": "dmx_artnet", "config": {"host": "127.0.0.1", "universe": 0}}
    return client.post("/api/devices", json=body).json()["id"]


def test_closing_the_page_gives_the_light_back(client):
    d = _api_device(client)
    with client.websocket_connect("/ws/dmx/preview") as ws:
        ws.send_json({"canaux": {str(d): {"1": 200}}})
        assert ws.receive_json() == {"erreur": "", "general": 1.0}
        assert _out(d, 1) == [200]
        ws.send_json({"canaux": {str(d): {"513": 200}}})
        assert "illisible" in ws.receive_json()["erreur"]
        assert _out(d, 1) == [200]
    deadline = time.monotonic() + 2
    while _out(d, 1) != [0] and time.monotonic() < deadline:
        time.sleep(0.01)
    assert _out(d, 1) == [0]


async def test_light_in_place_is_complete_and_ignores_the_general(db_session):
    d = _device(db_session)
    _add(db_session, make_fixture("PAR", d, 1, {"dimmer": 0, "red": 1}))
    pl = Pl(db_session, fire=None)
    await pl.dmx.send(d, {1: 200, 9: 50})  # le canal 9 n'est à aucun projecteur
    await grand_master.set_level(pl, 0.5)
    assert preview.in_place(entities.fixtures(db_session, 1)) == [
        {"device_id": d, "channel": 1, "value": 200},
        {"device_id": d, "channel": 2, "value": 0},
    ]


def test_light_in_place_route(client):
    data = {"device_id": _api_device(client), "base_channel": 3, "roles": {"dimmer": 0}}
    client.post("/api/entities/fixture", json={"name": "PC", "project_id": 1, "data": data})
    assert client.get("/api/dmx/in-place?project_id=1").json() == [
        {"device_id": data["device_id"], "channel": 3, "value": 0}
    ]


def test_the_menu_leads_to_the_page(client):
    [scene] = [k for k in client.get("/api/entities").json() if k["kind"] == "scene"]
    assert scene["page"] == "/p/memoires"


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_page_logic():
    done = subprocess.run(
        ["node", "--test", "packs/dmx/pages/memoires/memory.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr
