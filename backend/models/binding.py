from typing import TYPE_CHECKING

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .widget import Widget


class Binding(SQLModel, table=True):
    """Un déclencheur externe associé à un widget — cf. CAHIER_DES_CHARGES.md §4.

    Remplace le champ `Widget.midi_binding` de la v1, qui figeait deux choses : le protocole
    (MIDI et rien d'autre) et le nombre (un seul). Un widget peut maintenant porter plusieurs
    bindings, de kinds différents — le même pad déclenchable depuis un Launchpad **et** depuis
    une adresse OSC.

    `kind` est une chaîne libre déclarée par un pack ; `config` a la forme que ce pack attend
    (`{device_id, message, note, channel}` pour `midi`, `{address}` pour `osc`...).
    """

    id: int | None = Field(default=None, primary_key=True)
    widget_id: int = Field(foreign_key="widget.id", index=True)
    kind: str = Field(index=True)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))

    widget: "Widget" = Relationship(back_populates="bindings")
