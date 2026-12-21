"""SIMU-05b : une guirlande est une fixture du projet (`fixture_id`), R, V, B par ampoule.

Rôles, conversion niveaux ↔ canaux, direct et pose d'une salle sont dans le navigateur
(`packs/simu/ui/`), testés par `garland.test.mjs` que ce fichier lance."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from packs.simu import schema
from packs.simu.store import EXAMPLE

ROOT = Path(__file__).resolve().parents[2]


def _example() -> dict:
    return schema.load(json.loads(EXAMPLE.read_text(encoding="utf-8"))).model_dump(
        exclude_none=True
    )


def test_garland_link_is_kept_and_rgb_is_gone():
    doc = _example()
    assert "fixture_id" not in doc["gu"][0] and "rgb" not in doc["gu"][0]
    doc["gu"][0]["fixture_id"] = 12
    assert schema.load(doc).gu[0].fixture_id == 12


def test_old_file_with_rgb_still_reads():
    doc = _example()
    doc["gu"][0]["rgb"] = False
    assert schema.load(doc).gu[0].ad == doc["gu"][0]["ad"]


def test_room_keeps_garlands_without_their_fixture():
    doc = _example()
    gu = [{**doc["gu"][0], "fixture_id": 12}]
    room = {
        "nom": "Salle",
        "W": 8,
        "D": 6,
        "H": 4,
        "sol": "bois",
        "fond": "velours",
        "fx": [],
        "gu": gu,
    }
    out = schema.load_room(room)
    assert out["gu"][0]["n"] == gu[0]["n"] and "fixture_id" not in out["gu"][0]
    del room["gu"]
    assert "gu" not in schema.load_room(room)  # fiche d'avant : le spectacle garde les siennes


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_garland_logic():
    run = subprocess.run(
        ["node", "--test", "packs/simu/ui/garland.test.mjs"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout + run.stderr
