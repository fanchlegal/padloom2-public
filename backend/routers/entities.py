from fastapi import APIRouter, Depends, status
from sqlmodel import Session

import entities
from db import get_session
from models import Entity
from schemas.entity import EntityCreate, EntityRead, EntityUpdate
from services import entities as entities_service

# Un seul routeur pour tous les types d'objets d'un projet — projecteurs, mémoires, modèles,
# et ce qu'un pack déclarera demain. Ajouter un type d'entité ne coûte ni routeur, ni schéma,
# ni page (cf. CAHIER_DES_CHARGES.md §2, tâches R1 et R3).
router = APIRouter(prefix="/api/entities", tags=["entities"])


@router.get("", response_model=list[dict])
def list_kinds() -> list[dict]:
    """Les types d'entités déclarés : `[{kind, label, fields, editable, page, scoped}]`.

    `fields` décrit la forme de `data` dans le même vocabulaire que les champs de bloc — c'est
    ce qui permet au frontend de rendre une page d'édition pour un `kind` qu'il ne connaît pas,
    donc à un pack d'en ajouter un sans écrire une ligne de frontend (R3)."""
    return entities.meta()


@router.get("/{kind}", response_model=list[dict])
def list_entities(kind: str, project_id: int | None = None, session: Session = Depends(get_session)) -> list[dict]:
    """`[{"id", "name", ...}]` — de quoi remplir un menu déroulant sans que le frontend
    sache de quelle sorte d'objet il s'agit. Un `kind` peut être « virtuel » (les groupes
    audio ne sont pas une table), d'où le passage par un listeur plutôt qu'une requête."""
    return entities.list_entities(session, kind, project_id)


@router.post("/{kind}", response_model=EntityRead, status_code=status.HTTP_201_CREATED)
def create_entity(kind: str, data: EntityCreate, session: Session = Depends(get_session)) -> Entity:
    return entities_service.create_entity(session, kind, data)


@router.get("/{kind}/{entity_id}", response_model=EntityRead)
def get_entity(kind: str, entity_id: int, session: Session = Depends(get_session)) -> Entity:
    return entities_service.get_entity(session, kind, entity_id)


@router.patch("/{kind}/{entity_id}", response_model=EntityRead)
def update_entity(
    kind: str, entity_id: int, data: EntityUpdate, session: Session = Depends(get_session)
) -> Entity:
    return entities_service.update_entity(session, kind, entity_id, data)


@router.delete("/{kind}/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entity(kind: str, entity_id: int, session: Session = Depends(get_session)) -> None:
    entities_service.delete_entity(session, kind, entity_id)
