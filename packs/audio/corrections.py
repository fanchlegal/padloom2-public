"""Les corrections de volume acceptées : quels sons en ont une, et la mesure de ceux d'un projet.

Une correction est une entité (`audio_level`) du projet où on l'a acceptée : elle part donc avec son export.
Elle désigne le son par l'empreinte de son CONTENU, pas par son nom : renommer, déplacer ou importer le
fichier ne la perd pas, et le remplacer par un autre son ne la lui donne pas. Elle vaut partout où ce son
est joué, quel que soit le projet : au moment de lire un fichier, rien ne dit pour quel projet (DEC-186).
"""

import asyncio
import hashlib
import logging
import math
import os
import threading
from collections import deque
from collections.abc import Iterable, Iterator

from sqlmodel import Session, select

from blocks import library
from db import engine as _engine
from errors import InvalidEntityError
from models import Entity, View
from services.project_export import quoted_in
from services.projects import get_project

from . import files, loudness

KIND = "audio_level"

_logger = logging.getLogger("padloom2.audio")

_Stamp = tuple[str, int, int]  # chemin, date et taille : un fichier remplacé est relu
_prints: dict[_Stamp, str] = {}
_measures: dict[_Stamp, loudness.Loudness | None] = {}  # None = illisible


def _stamp(path: str) -> _Stamp:
    stat = os.stat(path)
    return path, stat.st_mtime_ns, stat.st_size


def _fingerprint(stamp: _Stamp) -> str:
    if stamp not in _prints:
        with open(stamp[0], "rb") as handle:
            _prints[stamp] = hashlib.file_digest(handle, "sha256").hexdigest()
    return _prints[stamp]


# --- à la lecture -------------------------------------------------------------------


def _rows(session: Session) -> list[Entity]:
    return list(session.exec(select(Entity).where(Entity.kind == KIND)).all())


def _gains(rows: list[Entity]) -> dict[str, float]:
    gains: dict[str, float] = {}
    for row in rows:
        key, gain = row.data.get("sound"), row.data.get("gain_db")
        # Un projet importé peut contenir n'importe quoi : une ligne abîmée ne doit pas annuler les autres.
        if isinstance(key, str) and isinstance(gain, (int, float)) and math.isfinite(gain):
            gains[key] = min(gain, gains.get(key, gain))
    return gains


async def gain_for(path: str) -> float:
    """Les décibels à appliquer à ce fichier, 0 sans correction. Un souci ici ne doit jamais empêcher un son
    de partir : il part alors à son niveau d'origine."""
    try:
        with Session(_engine) as session:
            gains = _gains(_rows(session))
        if not gains:
            return 0.0
        stamp = _stamp(path)
        key = _prints.get(stamp) or await asyncio.to_thread(_fingerprint, stamp)
        return gains.get(key, 0.0)
    except Exception:
        _logger.warning("Correction de volume illisible pour « %s » : joué tel quel", path, exc_info=True)
        return 0.0


# --- la mesure, en arrière-plan -----------------------------------------------------

_queue: deque[_Stamp] = deque()
_worker: threading.Thread | None = None
_lock = threading.Lock()


def _work() -> None:
    global _worker
    while True:
        with _lock:
            if not _queue:
                _worker = None
                return
            stamp = _queue[0]  # reste dans la file pendant la mesure : pas demandé deux fois
        result = None
        try:
            _fingerprint(stamp)
            result = loudness.measure(stamp[0])
        except Exception as exc:
            _logger.warning("Son illisible, niveau non mesuré : %s", exc)
        _measures[stamp] = result
        with _lock:
            _queue.popleft()


def _request(stamp: _Stamp) -> None:
    """Un seul fil d'exécution, un son à la fois : dix sons demandés ensemble ne prennent pas toute la
    machine. `daemon` : arrêter padloom2 n'attend pas la fin d'une mesure."""
    global _worker
    with _lock:
        if stamp not in _queue:
            _queue.append(stamp)
        if _worker is None:
            _worker = threading.Thread(target=_work, name="niveau-des-sons", daemon=True)
            _worker.start()


# --- les sons d'un projet -----------------------------------------------------------


def _nested_blocks(data: object) -> Iterator[tuple[str, dict]]:
    """Les blocs rangés dans une entité (la timeline d'une séquence), reconnus à leur forme."""
    if isinstance(data, list):
        for item in data:
            yield from _nested_blocks(item)
    elif isinstance(data, dict):
        if isinstance(data.get("type"), str) and isinstance(data.get("config"), dict):
            yield data["type"], data["config"]
        for value in data.values():
            yield from _nested_blocks(value)


def _blocks(session: Session, project_id: int) -> Iterator[tuple[str, dict]]:
    views = select(View).where(View.project_id == project_id, View.is_template == False)  # noqa: E712
    for view in session.exec(views).all():
        yield "script", {"code": view.init_script or ""}
        for widget in view.widgets:
            for node in widget.block_flow.graph_data.get("nodes", []) if widget.block_flow else []:
                yield node.get("type", ""), node.get("data") or {}
    for entity in session.exec(select(Entity).where(Entity.project_id == project_id)).all():
        yield from _nested_blocks(entity.data)


def sounds_in(blocks: Iterable[tuple[str, dict]]) -> set[str]:
    """Les fichiers que ces blocs jouent, et ceux que leurs scripts nomment en entier."""
    found: set[str] = set()
    for kind, config in blocks:
        for field in (library.get_meta(kind) or {}).get("fields", []):
            if field["type"] == "audio_file_select" and config.get(field["key"]):
                found.add(str(config[field["key"]]))
        if isinstance(config.get("code"), str):
            # Un script nomme ses fichiers dans son code : pl.audio.play("orage.wav").
            found |= {
                name
                for name in quoted_in(config["code"])
                if os.path.splitext(name)[1].lower() in files._AUDIO_EXTENSIONS
                and os.path.isfile(files.resolve_audio_path(name))
            }
    return found


def project_sounds(session: Session, project_id: int) -> list[str]:
    return sorted(sounds_in(_blocks(session, project_id)), key=str.lower)


def _line(file: str, state: str) -> dict:
    return {"file": file, "state": state, "sound": None, "lufs": None, "proposal": 0.0, "gain": None, "here": False}


def levels(session: Session, project_id: int) -> list[dict]:
    """Une ligne par son du projet. Demande au passage la mesure de ceux qui n'en ont pas encore : la page
    revient chercher le résultat."""
    get_project(session, project_id)  # 404 si le projet n'existe pas
    rows = _rows(session)
    gains = _gains(rows)
    here = {
        row.data["sound"]: row.name for row in rows if row.project_id == project_id and row.data.get("sound") in gains
    }
    found = []
    for file in project_sounds(session, project_id):
        line = _line(file, "missing")
        found.append(line)
        try:
            stamp = _stamp(files.resolve_audio_path(file))
        except OSError:
            continue
        if stamp not in _measures:
            _request(stamp)
            line["state"] = "pending"
            continue
        measured = _measures[stamp]
        if measured is None:
            line["state"] = "unreadable"
            continue
        key = _fingerprint(stamp)
        line |= {
            "state": "silent" if measured.lufs is None else "measured",
            "sound": key,
            "lufs": measured.lufs,
            "proposal": loudness.proposed_gain(measured),
            "gain": gains.get(key),
            "here": key in here,
        }
    if not any(line["state"] == "pending" for line in found):
        # Une correction dont le son n'est plus dans le projet : montrée, sinon rien ne permettrait de la retirer.
        listed = {line["sound"] for line in found}
        found += [
            _line(name, "unused") | {"sound": key, "gain": gains[key], "here": True}
            for key, name in here.items()
            if key not in listed
        ]
    return found


def accept(session: Session, project_id: int, wanted: list[str]) -> None:
    """Garde la correction proposée pour ces fichiers. Recalculée ici : la page ne choisit pas la valeur."""
    kept = set()
    for line in levels(session, project_id):
        if line["file"] in wanted and line["proposal"] and not line["here"] and line["sound"] not in kept:
            kept.add(line["sound"])
            data = {"sound": line["sound"], "gain_db": line["proposal"]}
            session.add(Entity(kind=KIND, name=line["file"], project_id=project_id, data=data))
    session.commit()


def remove(session: Session, sounds: list[str]) -> None:
    """Rend à ces sons leur niveau d'origine, dans tous les projets : une correction restée ailleurs
    continuerait de s'appliquer."""
    for row in _rows(session):
        if row.data.get("sound") in sounds:
            session.delete(row)
    session.commit()


# --- ce que le pack déclare ---------------------------------------------------------


def list_names(session: Session, project_id: int | None) -> list[dict]:
    return [{"id": r.id, "name": r.name} for r in _rows(session) if project_id in (None, r.project_id)]


def validate(_session: Session, data: dict) -> dict:
    sound, gain = data.get("sound"), data.get("gain_db")
    if not isinstance(sound, str) or not isinstance(gain, (int, float)) or not math.isfinite(gain):
        raise InvalidEntityError("Correction de volume : il faut `sound` (l'empreinte du son) et `gain_db`")
    return {"sound": sound, "gain_db": gain}
