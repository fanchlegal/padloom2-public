"""SIMU-05 : un projecteur du simulateur est une fixture du projet (`fixture_id`).

La liaison se fait dans le navigateur, par l'API générique des entités : sa logique (rôles par
type, réconciliation, fixture disparue) est dans `packs/simu/ui/patch.ts`, testée par
`patch.test.mjs` que ce fichier lance."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from packs.simu import schema
from packs.simu.store import EXAMPLE
from services.archive_refs import remap_ids_deep

ROOT = Path(__file__).resolve().parents[2]


def test_fixture_id_is_kept_and_optional():
    doc = schema.load(json.loads(EXAMPLE.read_text(encoding="utf-8"))).model_dump(exclude_none=True)
    assert "fixture_id" not in doc["fx"][0]  # hors patch : rien n'est écrit
    doc["fx"][0]["fixture_id"] = 12
    assert schema.load(doc).fx[0].fixture_id == 12


def test_project_import_rewrites_the_link():
    """Un spectacle rangé dans une entité du projet : l'import d'un projet donne de nouveaux
    ids aux fixtures, et réécrit `fixture_id` sans rien savoir du simulateur."""
    data = {"projet": {"fx": [{"id": 1, "fixture_id": 12}, {"id": 2, "fixture_id": 99}]}}
    out = remap_ids_deep(data, {"fixture": {12: 40}})
    assert [f["fixture_id"] for f in out["projet"]["fx"]] == [40, None]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_patch_logic():
    run = subprocess.run(
        ["node", "--test", "packs/simu/ui/patch.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr
