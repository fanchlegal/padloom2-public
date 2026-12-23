"""Le serveur tel qu'il démarre pour de vrai. `conftest.py` importe les packs dans un autre ordre, et
peut donc cacher un import circulaire qui prive l'application de ses blocs (BUG-103)."""

import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent

BOOT = """
import json, main
from blocks import library
print(json.dumps({"erreurs": library.errors(), "blocs": [b["kind"] for b in library.catalog()]}))
"""


def test_every_block_loads_in_a_fresh_process(tmp_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path}/neuve.db", "PYTHONPATH": str(BACKEND)}
    done = subprocess.run(
        [sys.executable, "-c", BOOT], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
    seen = json.loads(done.stdout.splitlines()[-1])
    assert seen["erreurs"] == {}
    assert {"panic", "delay", "condition", "script"} <= set(seen["blocs"])
