"""Le type d'objet que ce pack déclare : la séquence (une timeline de blocs).

Déplacé depuis `backend/domain_entities.py` en R4.
"""

from dataclasses import dataclass, field
from typing import Iterable

from sqlmodel import Session, select

from models import Entity


# --- lecture générique -------------------------------------------------------------


def rows(session: Session, kind: str, project_id: int | None = None) -> list[Entity]:
    query = select(Entity).where(Entity.kind == kind)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return list(session.exec(query).all())


def row(session: Session, kind: str, entity_id: int | None) -> Entity | None:
    """L'entité si elle existe **et** qu'elle est bien de ce `kind` — un id qui désigne une
    Scene ne doit pas se faire passer pour une Fixture maintenant qu'ils partagent la table."""
    if entity_id is None:
        return None
    entity = session.get(Entity, entity_id)
    return entity if entity is not None and entity.kind == kind else None


# --- séquences (pack sequences) ----------------------------------------------------


@dataclass(frozen=True)
class Sequence:
    id: int
    name: str
    project_id: int | None
    tracks: list[dict] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)

    @classmethod
    def of(cls, entity: Entity) -> "Sequence":
        d = entity.data
        return cls(
            id=entity.id,
            name=entity.name,
            project_id=entity.project_id,
            tracks=d.get("tracks") or [],
            blocks=d.get("blocks") or [],
        )


def sequence(session: Session, sequence_id: int | None) -> Sequence | None:
    entity = row(session, "sequence", sequence_id)
    return None if entity is None else Sequence.of(entity)


def sequences(session: Session, project_id: int | None = None) -> list[Sequence]:
    return [Sequence.of(e) for e in rows(session, "sequence", project_id)]




# --- déclaration pour le registre du noyau ---


def list_sequences(session: Session, project_id: int | None) -> list[dict]:
    return [{"id": s.id, "name": s.name} for s in sequences(session, project_id)]


