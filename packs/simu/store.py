"""Le spectacle d'un projet padloom2 : l'état courant, ses versions et ses rendus, en Entity.

Un projet padloom2 **est** un spectacle (`.dev/SIMU-CDC.md`, « Comment un spectacle vit dans
l'outil »). Tout ce que le simulateur garde est donc une Entity du projet, que l'export d'un
projet emporte déjà sans rien savoir du simulateur (DEC-133) :

    simu_show     un par projet : le document du simulateur (créé à la première ouverture)
    simu_version  une copie datée : {"id": "AAAAMMJJ-HHMMSS", "nom", "projet": document}
    simu_render   une image ou un PDF envoyé : {"version", "fichier", "type", "b64"}, plus
                  {"tableau": id} pour l'image de référence d'un tableau
    simu_modele   un objet 3D importé (`.glb`) : {"nom", "hash", "b64"} ; un élément du
                  spectacle le désigne par `hash`, l'empreinte de son contenu (DEC-160)

Et hors projet (`project_id` nul, donc jamais dans l'export d'un projet, DEC-139) :

    simu_salle    une fiche de salle : plateau, accroche de base, adresses (`schema.Room`)

L'identifiant d'une version est sa date, pas l'id de l'Entity : il survit à un import (qui
renumérote tout), et c'est par lui qu'un rendu retrouve sa version.
"""

import base64
import copy
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlmodel import Session, select

from models import Entity
from services.projects import get_project

from . import schema

SHOW, VERSION, RENDER, MODEL = "simu_show", "simu_version", "simu_render", "simu_modele"
# Taille d'un `.glb`, la même que dans la page (`engine/glb.ts`, MAX_BYTES).
MODEL_MAX = 10 * 1024 * 1024
# Hors projet (`project_id` nul) : la bibliothèque de salles, commune à tous les spectacles.
ROOM = "simu_salle"
EXAMPLE = Path(__file__).resolve().parent / "exemple.json"
# Un spectacle neuf : un plateau nu et une mémoire vide (le schéma en veut au moins une).
EMPTY: dict[str, Any] = {
    "v": schema.VERSION,
    "nom": "",
    "W": 8,
    "D": 6,
    "H": 4.2,
    "sol": "bois",
    "fond": "velours",
    "haze": 16,
    "cam": {"az": 0, "el": 1, "d": 11.2, "ty": 1.95},
    "fx": [],
    "gu": [],
    "it": [],
    "cues": [{"id": "t1", "n": "Mémoire 1", "v": "A", "fd": 3, "lv": {}, "co": {}, "g": {}, "pl": {}}],
}
_RENDER_TYPES = {".png": "image/png", ".pdf": "application/pdf", ".jpg": "image/jpeg", ".json": "application/json"}


class StoreError(ValueError):
    """Demande impossible sur le spectacle (nom de fichier refusé, version absente…)."""


class NotFound(StoreError):
    pass


def example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _rows(session: Session, kind: str, project_id: int) -> list[Entity]:
    return list(session.exec(select(Entity).where(Entity.kind == kind, Entity.project_id == project_id)).all())


def _doc(project: schema.Project) -> dict:
    return project.model_dump(exclude_none=True)


def _show(session: Session, project_id: int) -> Entity:
    """Le spectacle du projet ; à la première ouverture, un plateau vide au nom du projet."""
    found = _rows(session, SHOW, project_id)
    if found:
        return found[0]
    name = get_project(session, project_id).name  # NotFoundError si le projet n'existe pas
    doc = _doc(schema.load({**EMPTY, "nom": name}))
    entity = Entity(kind=SHOW, name=name, project_id=project_id, data=doc)
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return entity


def _write(session: Session, entity: Entity, doc: dict) -> None:
    entity.data = doc  # un dict neuf : SQLAlchemy ne voit pas une mutation en place du JSON
    entity.name = doc.get("nom") or entity.name
    session.add(entity)
    session.commit()


def _clean_name(name: str) -> str:
    return re.sub(r"[/\\:\s]+", " ", name).strip()[:80]


def read_show(session: Session, project_id: int) -> dict:
    return _doc(schema.load(_show(session, project_id).data))


def save_show(session: Session, project_id: int, doc: Any) -> str:
    """Valide puis enregistre l'état courant. Renvoie l'heure d'enregistrement."""
    project = _doc(schema.load(doc))  # invalide : rien n'est écrit
    _write(session, _show(session, project_id), project)
    return datetime.now().isoformat(timespec="seconds")


def _versions(session: Session, project_id: int) -> list[Entity]:
    return sorted(_rows(session, VERSION, project_id), key=lambda e: e.data["id"], reverse=True)


def list_versions(session: Session, project_id: int) -> list[dict[str, Any]]:
    renders: dict[str, list[str]] = {}
    for r in sorted(_rows(session, RENDER, project_id), key=lambda e: e.data["fichier"]):
        renders.setdefault(r.data["version"], []).append(r.data["fichier"])
    return [
        {"id": v.data["id"], "nom": v.data["nom"], "date": _date(v.data["id"]), "rendus": renders.get(v.data["id"], [])}
        for v in _versions(session, project_id)
    ]


def create_version(session: Session, project_id: int, name: str = "") -> str:
    """Copie datée de l'état enregistré. Renvoie son identifiant (la date)."""
    show = _show(session, project_id)
    taken = {v.data["id"] for v in _rows(session, VERSION, project_id)}
    vid = base = datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 2
    while vid in taken:
        vid, n = f"{base}-{n}", n + 1
    name = _clean_name(name)
    data = {"id": vid, "nom": name, "projet": copy.deepcopy(show.data)}
    session.add(Entity(kind=VERSION, name=f"{vid} {name}".strip(), project_id=project_id, data=data))
    session.commit()
    return vid


def rename_version(session: Session, project_id: int, vid: str, name: str) -> str:
    """Renomme une version ; son identifiant (la date) ne bouge pas, ses rendus la suivent."""
    found = next((v for v in _rows(session, VERSION, project_id) if v.data["id"] == vid), None)
    if found is None:
        raise NotFound(vid)
    name = _clean_name(name)
    found.data = {**found.data, "nom": name}  # un dict neuf, cf. `_write`
    found.name = f"{vid} {name}".strip()
    session.add(found)
    session.commit()
    return name


def restore_version(session: Session, project_id: int, vid: str) -> dict:
    """Remet une version en état courant. L'état d'avant est d'abord gardé en version, pour que
    revenir en arrière ne fasse jamais rien perdre."""
    found = next((v for v in _versions(session, project_id) if v.data["id"] == vid), None)
    if found is None:
        raise NotFound(vid)
    project = _doc(schema.load(found.data["projet"]))
    create_version(session, project_id, f"avant retour à {vid}")
    _write(session, _show(session, project_id), project)
    return project


def save_render(session: Session, project_id: int, filename: str, data: bytes, cue: str | None = None) -> dict[str, str]:
    """Garde une image ou un PDF envoyé, rattaché à la version de l'état enregistré : la
    dernière version si elle est identique à cet état, sinon une version créée pour l'occasion.
    Avec `cue` (l'identifiant d'un tableau), l'image devient la référence de ce tableau."""
    suffix = Path(filename).suffix.lower()
    if suffix not in _RENDER_TYPES:
        raise StoreError(f"Type de fichier refusé : {suffix or filename}")
    current = _show(session, project_id).data
    latest = _versions(session, project_id)[:1]
    vid = latest[0].data["id"] if latest and latest[0].data["projet"] == current else ""
    if not vid:
        vid = create_version(session, project_id, "envoi")
    taken = {r.data["fichier"] for r in _rows(session, RENDER, project_id)}
    stem = base = f"{vid} {_clean_name(Path(filename).stem)}"
    n = 2
    while f"{stem}{suffix}" in taken:  # deux envois identiques : le second ne masque pas le premier
        stem, n = f"{base}-{n}", n + 1
    name = f"{stem}{suffix}"
    # ponytail: l'image est en base64 dans l'Entity (+33 %) pour voyager avec l'export du
    # projet sans toucher au noyau ; à revoir si les PDF dépassent quelques Mo (DEC-133).
    payload = {"version": vid, "fichier": name, "type": _RENDER_TYPES[suffix], "b64": base64.b64encode(data).decode()}
    if cue:
        payload["tableau"] = cue
    session.add(Entity(kind=RENDER, name=name, project_id=project_id, data=payload))
    session.commit()
    return {"version": vid, "fichier": name}


def references(session: Session, project_id: int) -> dict[str, str]:
    """L'image de référence de chaque tableau : la dernière gardée pour lui."""
    query = select(Entity).where(Entity.kind == RENDER, Entity.project_id == project_id).order_by(Entity.id)
    return {r.data["tableau"]: r.data["fichier"] for r in session.exec(query).all() if r.data.get("tableau")}


def read_render(session: Session, project_id: int, filename: str) -> tuple[bytes, str]:
    found = next((r for r in _rows(session, RENDER, project_id) if r.data["fichier"] == filename), None)
    if found is None:
        raise NotFound(filename)
    return base64.b64decode(found.data["b64"]), found.data["type"]


def _model(session: Session, project_id: int, digest: str) -> Entity | None:
    query = select(Entity).where(
        Entity.kind == MODEL, Entity.project_id == project_id, Entity.data["hash"].as_string() == digest
    )
    return session.exec(query).first()


def save_model(session: Session, project_id: int, name: str, data: bytes) -> str:
    """Garde un `.glb` dans le projet et renvoie son empreinte. Le même fichier importé deux fois
    n'est gardé qu'une fois. La page l'a déjà lu en entier (`glb.ts`) ; ici, seulement l'en-tête
    et la taille.

    ponytail: jamais effacé avec son dernier élément — une version ou *Annuler* peut encore le
    demander. À purger (modèles que ni le spectacle ni une version ne citent) si les exports
    gonflent."""
    get_project(session, project_id)  # NotFoundError si le projet n'existe pas
    if len(data) > MODEL_MAX:
        raise StoreError(f"Fichier trop lourd : {MODEL_MAX // 1024 // 1024} Mo au plus.")
    if len(data) < 20 or data[:4] != b"glTF" or int.from_bytes(data[8:12], "little") > len(data):
        raise StoreError("Ce fichier n'est pas un modèle .glb complet.")
    digest = hashlib.sha256(data).hexdigest()
    if _model(session, project_id, digest) is None:
        name = _clean_name(name) or "Objet"
        payload = {"nom": name, "hash": digest, "b64": base64.b64encode(data).decode()}
        session.add(Entity(kind=MODEL, name=name, project_id=project_id, data=payload))
        session.commit()
    return digest


def read_model(session: Session, project_id: int, digest: str) -> bytes:
    found = _model(session, project_id, digest)
    if found is None:
        raise NotFound(digest)
    return base64.b64decode(found.data["b64"])


def list_names(session: Session, project_id: int | None, kind: str) -> list[dict]:
    """Listeur du registre des entités : le nom seulement, jamais le document ni l'image."""
    query = select(Entity.id, Entity.name).where(Entity.kind == kind)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return [{"id": i, "name": n} for i, n in session.exec(query).all()]


def list_rooms(session: Session, _project_id: int | None) -> list[dict]:
    """Listeur des salles : la fiche entière (quelques Ko), une salle n'appartient à aucun projet."""
    rows = session.exec(select(Entity).where(Entity.kind == ROOM).order_by(Entity.name)).all()
    return [{"id": e.id, "name": e.name, **e.data} for e in rows]


def _date(vid: str) -> str:
    return datetime.strptime(vid[:15], "%Y%m%d-%H%M%S").isoformat(timespec="seconds")
