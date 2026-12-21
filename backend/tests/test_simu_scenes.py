"""SIMU-06 : un tableau gardé est une mémoire (`scene_id`).

La liaison se fait dans le navigateur, par l'API générique des entités : sa logique (canaux
d'un tableau, « qui a bougé gagne », brouillons, mémoire supprimée) est dans
`packs/simu/ui/scenes.ts`, testée par `scenes.test.mjs` que ce fichier lance."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from packs.simu import schema
from packs.simu.store import EXAMPLE
from services.archive_refs import remap_ids_deep

ROOT = Path(__file__).resolve().parents[2]


def test_scene_id_and_sm_are_kept_and_optional():
    doc = schema.load(json.loads(EXAMPLE.read_text(encoding="utf-8"))).model_dump(exclude_none=True)
    assert "scene_id" not in doc["cues"][0]
    doc["cues"][0]["scene_id"] = 12
    doc["cues"][1]["sm"] = True
    cues = schema.load(doc).cues
    assert (cues[0].scene_id, cues[1].sm) == (12, True)


def test_project_import_rewrites_the_link():
    """L'import d'un projet renumérote les mémoires et réécrit `scene_id` dans le spectacle sans
    rien savoir du simulateur ; une mémoire absente de l'archive laisse le tableau sans lien."""
    data = {"cues": [{"id": "t1", "scene_id": 12}, {"id": "t2", "scene_id": 99}]}
    out = remap_ids_deep(data, {"scene": {12: 40}})
    assert [c["scene_id"] for c in out["cues"]] == [40, None]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_scene_logic():
    run = subprocess.run(
        ["node", "--test", "packs/simu/ui/scenes.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr
