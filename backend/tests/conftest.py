import pack_loader  # noqa: F401  (rend `packs/` importable — doit venir en premier)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from packs.audio import corrections as audio_corrections, sortie as audio_sortie
from packs.base import chronometre
from packs.dmx import relance as dmx_relance
from packs.exemples import premier_lancement
from packs.midi import dispatch as midi_dispatch
from packs.osc import input as osc_input
from packs.sauvegarde import loop as sauvegarde_loop
from packs.simu import live as simu_live
from packs.scheduler import loop as scheduler_loop
from packs.verrou import guard as verrou_guard
import models  # noqa: F401  (peuple SQLModel.metadata)
from blocks import library
import db
from db import get_session
from main import app
from models import Project


@pytest.fixture(autouse=True)
def _no_real_sound_corrections(monkeypatch):
    """Chaque lecture cherche si son fichier a une correction de volume : jamais dans la vraie base."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(audio_corrections, "_engine", engine)


@pytest.fixture(autouse=True)
def _no_real_sound_output(monkeypatch):
    """Ni lire ni écrire la vraie sortie son choisie, et jamais celle d'un autre test."""
    monkeypatch.setattr(audio_sortie, "_file", lambda: None)
    monkeypatch.setattr(audio_sortie, "_choice", None)


@pytest.fixture
def client(monkeypatch):
    # StaticPool : TestClient exécute les endpoints dans un thread de pool, et
    # une base sqlite en mémoire sans pool partagé redevient vide à chaque
    # nouvelle connexion/thread.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # `TestClient(app)` déclenche le vrai lifespan de `main.py`, qui appelle
    # désormais `midi_dispatch.resume_listening()` au démarrage (BUG-017) — sans
    # ce monkeypatch, cette requête DB partirait sur la VRAIE base de prod
    # (`db.engine`, capturée par `midi_dispatch` à l'import), en concurrence
    # avec le serveur réel si jamais il tourne en même temps sur cette machine.
    monkeypatch.setattr(midi_dispatch, "_engine", engine)
    monkeypatch.setattr(osc_input, "OSC_IN_PORT", 0)  # jamais le vrai port UDP du serveur en marche
    monkeypatch.setattr(simu_live, "ARTNET_PORT", 0)  # 6454 : test_live.py y écoute lui-même
    monkeypatch.setattr(simu_live, "OSC_PORT", 0)
    monkeypatch.setattr(osc_input, "_engine", engine)
    monkeypatch.setattr(audio_corrections, "_engine", engine)
    monkeypatch.setattr(scheduler_loop, "_engine", engine)  # jamais les vrais flows de la base en marche
    monkeypatch.setattr(sauvegarde_loop, "_database", lambda: None)  # ne copie pas la vraie base
    monkeypatch.setattr(premier_lancement, "_marker", lambda: None)  # n'ajoute pas les exemples à la vraie base
    monkeypatch.setattr(verrou_guard, "_marker", lambda: None)  # ni lire ni poser le vrai verrou
    monkeypatch.setattr(chronometre, "_file", lambda: None)  # ni lire ni écrire le vrai chronomètre
    monkeypatch.setattr(dmx_relance, "_file", lambda: None)  # ni lire ni écrire la vraie lumière
    monkeypatch.setattr(db, "upgrade", lambda: None)  # le lifespan migrerait la vraie base

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    with Session(engine) as seed_session:
        # Projet par défaut (id=1) : c'est ce que project_id=1 (défaut ORM sur
        # Device/Fixture/Scene) référence dans tous les tests qui ne testent pas
        # explicitement le multi-projet — cf. .dev/DECISIONS.md.
        seed_session.add(Project(id=1, name="Défaut"))
        seed_session.commit()

    def override_get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Project(id=1, name="Défaut"))
        session.commit()
        yield session


@pytest.fixture
def library_dir(tmp_path, monkeypatch):
    """Isole le catalogue de blocs sur un dossier temporaire — les tests qui créent des
    fichiers de blocs ne doivent jamais toucher les vrais `packs/*/blocks/`."""
    monkeypatch.setattr(pack_loader, "block_dirs", lambda: [tmp_path])
    monkeypatch.setattr(library, "DEFAULT_PACK_DIR", tmp_path)
    library.reload()
    yield tmp_path
    monkeypatch.undo()
    library.reload()
