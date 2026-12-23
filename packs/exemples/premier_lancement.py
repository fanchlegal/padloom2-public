"""Ajoute le projet « Exemples » à une installation neuve, une seule fois.

Un fichier vide à côté de la base dit que la question a été tranchée : le projet supprimé ne revient
pas, et une base déjà utilisée (mise à jour, machine de régie) n'est jamais touchée.
"""

import logging
from pathlib import Path

from sqlmodel import Session, func, select

from models import Device, Entity, Project, View

_logger = logging.getLogger(__name__)


def _marker() -> Path | None:
    """`None` si la base n'est pas un fichier : on ne saurait pas s'en souvenir, on n'ajoute rien."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve().parent / "exemples-ajoutes"


def is_new(session: Session) -> bool:
    """Rien d'autre que le projet vide créé par la première migration."""

    def rows(model) -> int:
        return session.exec(select(func.count()).select_from(model)).one()

    return rows(Project) <= 1 and not any(rows(model) for model in (View, Device, Entity))


def install(session: Session) -> list[str]:
    """Importe le projet ; renvoie les avertissements de l'import (aucun, si tout va bien)."""
    from services.project_import import import_project

    from .contenu import build

    return import_project(session, build().zip()).warnings


def run(engine) -> None:
    marker = _marker()
    if marker is None or marker.exists():
        return
    with Session(engine) as session:
        if is_new(session):
            for warning in install(session):
                _logger.warning("Projet « Exemples » : %s", warning)
    marker.touch()
