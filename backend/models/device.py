from typing import TYPE_CHECKING

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .project import Project


class Device(SQLModel, table=True):
    """Une cible de sortie configurée une fois et réutilisée — cf. CAHIER_DES_CHARGES.md §4.

    `kind` est une chaîne libre depuis R3, plus un enum : le transport est apporté par un pack
    (`dmx_artnet`, `dmx_usb`, `osc`, `midi` aujourd'hui ; `mqtt` ou ce qui viendra demain sans
    migration). Le noyau ne connaît aucun protocole ; il ne sait que « ce Device est de telle
    sorte, voici sa config ».
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str
    kind: str
    # dmx_artnet: {host, universe} · dmx_usb: {port} · osc: {host, port} · midi: {port_name}
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    # default=1 : confort des tests qui construisent Device(...) sans project_id (cf.
    # .dev/DECISIONS.md) — l'API, elle, exige toujours project_id explicitement.
    project_id: int = Field(default=1, foreign_key="project.id")

    project: "Project" = Relationship(back_populates="devices")
