"""SEQ-REC-04 : un fader enregistré pendant une prise pose quelques points, pas un bloc par valeur :
`packs/sequences/ui/faderTake.ts`, testé par `faderTake.test.mjs` que ce fichier lance."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_fader_take():
    run = subprocess.run(
        ["node", "--test", "packs/sequences/ui/faderTake.test.mjs"], cwd=ROOT, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr
