"""SIMU-07 : les salles, une bibliothèque commune à tous les spectacles.

Une salle est une Entity `simu_salle` hors projet, lue et écrite par les routes génériques. La
copie dans un spectacle et la réécriture des mémoires se font dans le navigateur
(`packs/simu/ui/rooms.ts`), testées par `rooms.test.mjs` que ce fichier lance."""

import io
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
E = "/api/entities/simu_salle"


def _room(client, nom: str = "Salle des fêtes") -> dict:
    show = client.get(f"/api/simu/projets/{_project(client)}").json()
    fx = [{**f, "fixture_id": 12} for f in show["fx"]]
    return {"nom": nom, "W": 9, "D": 7, "H": 5, "sol": "noir", "fond": "cyclo", "fx": fx, "roles": {"1": {"dimmer": 0}}}


def _project(client, name: str = "Rhinocéros") -> int:
    return client.post("/api/projects", json={"name": name}).json()["id"]


def test_room_belongs_to_no_project_and_loses_its_fixture_links(client):
    room = _room(client)
    resp = client.post(E, json={"name": room["nom"], "data": room})
    assert resp.status_code == 201, resp.text
    assert resp.json()["project_id"] is None
    listed = client.get(E).json()
    assert [r["nom"] for r in listed] == ["Salle des fêtes"]
    assert all("fixture_id" not in f for f in listed[0]["fx"])
    assert listed[0]["roles"] == {"1": {"dimmer": 0}}
    # Une salle se voit de tous les projets.
    assert client.get(f"{E}?project_id={_project(client, 'Ubu')}").json() == listed


def test_invalid_room_is_refused(client):
    room = _room(client)
    assert client.post(E, json={"name": "x", "data": {**room, "sol": "herbe"}}).status_code == 400
    assert client.post(E, json={"name": "x", "data": {**room, "nom": ""}}).status_code == 400


def test_room_is_updated_in_place(client):
    room = _room(client)
    rid = client.post(E, json={"name": room["nom"], "data": room}).json()["id"]
    assert client.patch(f"{E}/{rid}", json={"data": {**room, "W": 12}}).status_code == 200
    assert client.get(E).json()[0]["W"] == 12


def test_project_export_does_not_carry_the_rooms(client):
    room = _room(client)
    client.post(E, json={"name": room["nom"], "data": room})
    pid = _project(client, "Ubu")
    client.get(f"/api/simu/projets/{pid}")
    archive = json.loads(zipfile.ZipFile(io.BytesIO(client.get(f"/api/projects/{pid}/export").content)).read("project.json"))
    kinds = {e["kind"] for e in archive["entities"]}
    assert "simu_show" in kinds and "simu_salle" not in kinds


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_room_logic():
    run = subprocess.run(["node", "--test", "packs/simu/ui/rooms.test.mjs"], cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
