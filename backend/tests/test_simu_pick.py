"""SIMU-08 / ERGO-1 : la règle de sélection du plan de feu et de l'image (le plus proche gagne,
égalité et déplacement selon le temps, re-clic = suivant) est dans `packs/simu/ui/pick.ts`, testée par
`pick.test.mjs` que ce fichier lance."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_pick_rule():
    run = subprocess.run(
        ["node", "--test", "packs/simu/ui/pick.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr
