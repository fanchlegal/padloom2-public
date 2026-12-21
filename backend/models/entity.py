from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .project import Project


class Entity(SQLModel, table=True):
    """Un enregistrement nommé dont un pack définit la forme — cf. CAHIER_DES_CHARGES.md §4.

    Remplace les tables `Fixture`, `FixtureProfile`, `Scene` et `Sequence` de la v1 : toutes
    étaient déjà `(id, name, project_id, + blobs JSON)`, seule la forme de `data` changeait, et
    c'est justement ce que le noyau n'a pas à connaître (invariant 1).

    `kind` est une chaîne libre déclarée par un pack (`fixture`, `scene`, `thermostat`...).
    `project_id` est nullable : une bibliothèque globale (les modèles de projecteur) n'appartient
    à aucun projet, comme une Vue-modèle.
    """

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(index=True)
    name: str
    project_id: int | None = Field(default=None, foreign_key="project.id", index=True)
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))

    project: Optional["Project"] = Relationship(back_populates="entities")
