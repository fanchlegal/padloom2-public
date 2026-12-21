"""CRUD générique des entités. Le noyau ne connaît aucun `kind` : il stocke un nom, un
projet et un blob `data`, et délègue la cohérence à un validateur que le pack enregistre
(cf. `entities.register_validator`)."""

from sqlmodel import Session, select

import entities
from errors import NotFoundError
from models import Entity
from schemas.entity import EntityCreate, EntityUpdate


def list_entities(session: Session, kind: str, project_id: int | None = None) -> list[Entity]:
    query = select(Entity).where(Entity.kind == kind)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return list(session.exec(query.order_by(Entity.name)).all())


def get_entity(session: Session, kind: str, entity_id: int) -> Entity:
    entity = session.get(Entity, entity_id)
    # Le `kind` fait partie de l'identité : maintenant que tout partage une table, un id de
    # Scene ne doit pas répondre sur /api/entities/fixture/{id}.
    if entity is None or entity.kind != kind:
        raise NotFoundError(kind, entity_id)
    return entity


def create_entity(session: Session, kind: str, data: EntityCreate) -> Entity:
    payload = entities.validate(session, kind, data.data)
    entity = Entity(kind=kind, name=data.name, project_id=data.project_id, data=payload)
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return entity


def update_entity(session: Session, kind: str, entity_id: int, data: EntityUpdate) -> Entity:
    entity = get_entity(session, kind, entity_id)
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes:
        entity.name = changes["name"]
    if "data" in changes:
        entity.data = entities.validate(session, kind, changes["data"])
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return entity


def delete_entity(session: Session, kind: str, entity_id: int) -> None:
    session.delete(get_entity(session, kind, entity_id))
    session.commit()
