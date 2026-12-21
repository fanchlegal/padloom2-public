from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .project import Project
    from .view_version import ViewVersion
    from .widget import Widget


class CanvasMode(str, Enum):
    grid = "grid"
    free = "free"


class View(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    description: str | None = None
    canvas_mode: CanvasMode = CanvasMode.grid
    canvas_config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    # NULL uniquement pour un modèle (is_template=True) : un modèle est une bibliothèque
    # globale, pas rattachée à un projet (cf. .dev/DECISIONS.md) — une vue réelle a toujours
    # un project_id.
    project_id: int | None = Field(default=None, foreign_key="project.id")
    is_template: bool = Field(default=False)
    # Exécuté une fois côté serveur quand cette Vue passe de 0 à 1 Player affiché
    # (premier "hello" WS, cf. live.py/routers/live.py) — même bac à sable que le
    # bloc `script` (blocks/view_init.py réutilise blocks/pl.py::Pl).
    init_script: str | None = Field(default=None)

    project: Optional["Project"] = Relationship(back_populates="views")
    widgets: list["Widget"] = Relationship(
        back_populates="view",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )

    versions: list["ViewVersion"] = Relationship(
        back_populates="view",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )

    @property
    def widget_count(self) -> int:
        """Pour ViewSummary (page d'accueil) — évite de renvoyer tous les
        Widgets juste pour en afficher le nombre."""
        return len(self.widgets)
