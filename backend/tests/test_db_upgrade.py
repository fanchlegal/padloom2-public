import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parents[1]


def test_fresh_database_is_migrated_at_startup(tmp_path: Path) -> None:
    """Base neuve, dossier courant quelconque : la migration du démarrage l'amène à `head`."""
    db_file = tmp_path / "data" / "padloom2.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db_file}", "PYTHONPATH": str(BACKEND)}
    subprocess.run([sys.executable, "-c", "import db; db.upgrade()"], cwd=tmp_path, env=env, check=True)

    head = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini"))).get_current_head()
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("select version_num from alembic_version").fetchone() == (head,)
        tables = {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}
    assert {"project", "view", "widget", "device"} <= tables
