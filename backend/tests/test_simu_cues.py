"""SIMU-UX-2b : « + Nouvelle » au noir, « Dupliquer », lumières éteintes pour regarder en Vue 3D :
`packs/simu/ui/cues.ts`, testé par
`cues.test.mjs` que ce fichier lance."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_cue_making():
    run = subprocess.run(
        ["node", "--test", "packs/simu/ui/cues.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr
