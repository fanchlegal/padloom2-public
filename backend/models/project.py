from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .device import Device
    from .entity import Entity
    from .view import View


class Project(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str

    views: list["View"] = Relationship(
        back_populates="project",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    devices: list["Device"] = Relationship(
        back_populates="project",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    # Une seule relation là où il y en avait trois (scenes, sequences, et les fixtures via
    # leur Device) : le noyau n'a plus à énumérer les sortes d'objets d'un projet.
    entities: list["Entity"] = Relationship(
        back_populates="project",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
