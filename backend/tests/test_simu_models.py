"""SIMU-GLB : un `.glb` importé est gardé dans le projet, désigné par l'empreinte de son contenu,
et suit l'export du projet. Sa lecture est dans `packs/simu/engine/glb.ts` (`glb.test.mjs`, lancé
d'ici)."""

import hashlib
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
S = "/api/simu/projets"


def _glb(body: bytes = b"{}  " * 4) -> bytes:
    return struct.pack("<4sIIII", b"glTF", 2, 20 + len(body), len(body), 0x4E4F534A) + body


def _project(client, name: str = "Rhinocéros") -> int:
    return client.post("/api/projects", json={"name": name}).json()["id"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_reader():
    run = subprocess.run(
        ["node", "--test", "packs/simu/engine/glb.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_model_is_kept_once_and_travels_with_the_project(client):
    pid, data = _project(client), _glb()
    digest = client.post(f"{S}/{pid}/modeles?nom=Fauteuil", content=data).json()["hash"]
    assert digest == hashlib.sha256(data).hexdigest()
    assert client.post(f"{S}/{pid}/modeles?nom=Encore", content=data).json()["hash"] == digest
    [row] = client.get(f"/api/entities/simu_modele?project_id={pid}").json()
    assert set(row) == {"id", "name"} and row["name"] == "Fauteuil"
    assert client.get(f"{S}/{pid}/modeles/{digest}").content == data

    show = client.get(f"{S}/{pid}").json()
    show["it"] = [{"id": 1, "t": "modele", "n": "Fauteuil", "c1": "#8a8378", "m": digest, "s": 0.6, "rx": 3}]
    assert client.put(f"{S}/{pid}", json=show).status_code == 200
    exported = client.get(f"/api/projects/{pid}/export").content
    new = client.post("/api/projects/import", files={"file": ("p.zip", exported, "application/zip")}).json()["project_id"]
    assert client.get(f"{S}/{new}").json()["it"] == show["it"]
    assert client.get(f"{S}/{new}/modeles/{digest}").content == data


def test_bad_models_are_refused_and_nothing_is_kept(client):
    pid = _project(client)
    good = _glb()
    for bad in (b"", b"pas un modele, juste du texte", good[:-4], _glb(b" " * (10 * 1024 * 1024))):
        resp = client.post(f"{S}/{pid}/modeles?nom=x", content=bad)
        assert resp.status_code == 422, resp.text
    assert client.get(f"/api/entities/simu_modele?project_id={pid}").json() == []
    assert client.get(f"{S}/{pid}/modeles/{'0' * 64}").status_code == 404
    assert client.post(f"{S}/999/modeles?nom=x", content=good).status_code == 404

    show = client.get(f"{S}/{pid}").json()
    item = {"id": 1, "t": "modele", "n": "X", "c1": "#8a8378"}
    for extra in ({"m": "../../etc"}, {"m": "0" * 64, "rx": 4}):
        assert client.put(f"{S}/{pid}", json={**show, "it": [{**item, **extra}]}).status_code == 422
