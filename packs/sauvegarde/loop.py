"""Copie la base SQLite dans `sauvegardes/`, à côté d'elle, au démarrage puis à chaque nouveau jour.

Rien n'est effacé tant que la copie du jour n'est pas complète et relue : une base abîmée ou un
disque plein ne doit jamais coûter une ancienne copie.
"""

import asyncio
import filecmp
import logging
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

_logger = logging.getLogger(__name__)

KEEP = 10
# On regarde la date toutes les heures au lieu de dormir 24 h : l'horloge d'asyncio s'arrête pendant
# la veille d'un portable. Une copie ratée est donc aussi retentée l'heure suivante.
_TICK = 3600.0

_task: asyncio.Task | None = None


def _database() -> Path | None:
    """Le fichier de la base, ou `None` si elle n'est pas dans un fichier SQLite."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve()


def copies(database: Path) -> list[Path]:
    """Les copies faites par ce pack, de la plus ancienne à la plus récente. Un fichier renommé par
    l'utilisateur n'en fait pas partie : il n'est donc jamais effacé."""
    ours = re.compile(re.escape(database.stem) + r"-\d{4}-\d{2}-\d{2}-\d{6}\.db")
    return sorted(p for p in (database.parent / "sauvegardes").glob("*.db") if ours.fullmatch(p.name))


def copy(database: Path, now: datetime) -> Path | None:
    """Copie la base et ne garde que les `KEEP` dernières copies. `None` si rien n'a changé depuis la
    dernière : dix redémarrages de suite ne doivent pas chasser les copies des jours précédents."""
    folder = database.parent / "sauvegardes"
    folder.mkdir(exist_ok=True)
    draft = folder / f"{database.stem}-en-cours.db"
    draft.unlink(missing_ok=True)
    try:
        # `mode=ro` : sans lui, une base absente serait créée vide, puis « sauvegardée ».
        with (
            closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(draft)) as target,
        ):
            source.backup(target)
            verdict = target.execute("PRAGMA quick_check(1)").fetchone()[0]
        if verdict != "ok":
            raise sqlite3.DatabaseError(f"la base semble abîmée : {verdict}")
        previous = copies(database)
        if previous and filecmp.cmp(previous[-1], draft, shallow=False):
            return None
        done = folder / f"{database.stem}-{now:%Y-%m-%d-%H%M%S}.db"
        draft.replace(done)
    finally:
        draft.unlink(missing_ok=True)
    for old in copies(database)[:-KEEP]:
        old.unlink()
    return done


async def _loop(database: Path) -> None:
    last: date | None = None
    while True:
        now = datetime.now()
        if now.date() != last:
            try:
                await asyncio.to_thread(copy, database, now)
                last = now.date()
            except Exception as exc:
                _logger.error(
                    "Sauvegarde de %s impossible, nouvel essai dans une heure : %s", database, exc
                )
        await asyncio.sleep(_TICK)


def start() -> None:
    global _task
    database = _database()
    if _task is None and database is not None:
        _task = asyncio.get_running_loop().create_task(_loop(database))


def stop() -> None:
    global _task
    if _task is not None:
        _task.cancel()
    _task = None
