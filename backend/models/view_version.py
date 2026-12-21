from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Column
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .view import View


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ViewVersion(SQLModel, table=True):
    """Point de restauration d'une Vue (cf. .dev/DECISIONS.md DEC-72) : copie de sa grille, de son
    script d'init et de ses widgets avec leur flow de blocs et leur liaison MIDI. Supprimée avec la Vue."""

    id: int | None = Field(default=None, primary_key=True)
    view_id: int = Field(foreign_key="view.id")
    name: str
    created_at: datetime = Field(default_factory=_now)
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))

    view: "View" = Relationship(back_populates="versions")
