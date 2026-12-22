"""Les modèles de projecteur livrés sont du code frontend (`packs/dmx/ui/stock-profiles.ts`) : ils
ne passent jamais par l'API, donc rien d'autre que ce test ne vérifie qu'ils y seraient acceptés."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from packs.dmx.entities import _validate_fixture_profile

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_stock_profiles_are_valid_and_without_a_gap():
    script = (
        "import('./packs/dmx/ui/stock-profiles.ts')"
        ".then((m) => console.log(JSON.stringify(m.STOCK_PROFILES)))"
    )
    run = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    profiles = json.loads(run.stdout)
    assert len({p["name"] for p in profiles}) == len(profiles) >= 12
    for p in profiles:
        assert p["id"] < 0  # jamais l'identifiant d'un modèle de l'utilisateur
        # Un rôle écrit deux fois ferait un trou : le second décalage écraserait le premier.
        assert sorted(p["roles"].values()) == list(range(p["channel_count"])), p["name"]
        _validate_fixture_profile(None, p)
