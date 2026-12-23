import os
import sys
from pathlib import Path

from sqlalchemy import event
from sqlmodel import Session, create_engine

_BACKEND_DIR = Path(__file__).resolve().parent


def _user_data_dir() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "padloom2"
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "padloom2"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "padloom2"


# Dossier des données écrites à l'exécution (base, fichiers audio importés). Une copie du dépôt
# qui a déjà sa base dans `backend/` (lancée depuis `backend/`, comme dev et prod l'ont toujours
# été) la garde là : sans ce repli, une machine sans `DATABASE_URL` repartirait d'une base vide.
DATA_DIR = _BACKEND_DIR if (_BACKEND_DIR / "padloom2.db").exists() else _user_data_dir()

# `or` et pas un défaut de `get` : une ligne `DATABASE_URL=` vide dans `.env` vaut « absente ».
DATABASE_URL = os.environ.get("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'padloom2.db'}"

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
# `max_overflow=-1` : un flow garde sa connexion jusqu'à sa fin, parfois celle d'un son sans fin. Avec la
# limite par défaut (15), le seizième figerait tout le serveur 30 s.
engine = create_engine(DATABASE_URL, echo=False, connect_args=connect_args, max_overflow=-1)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    if not DATABASE_URL.startswith("sqlite"):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def get_session():
    with Session(engine) as session:
        yield session


def upgrade() -> None:
    """Amène la base à la dernière migration (`alembic upgrade head`), quel que soit le dossier
    courant. Appelé au démarrage du backend."""
    from alembic import command
    from alembic.config import Config

    if DATABASE_URL.startswith("sqlite:///"):
        Path(DATABASE_URL.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    config = Config(str(_BACKEND_DIR / "alembic.ini"))
    config.attributes["from_app"] = True
    command.upgrade(config, "head")
