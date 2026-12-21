from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .binding import Binding
    from .block_flow import BlockFlow
    from .view import View


class Widget(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    view_id: int = Field(foreign_key="view.id")
    # Numéro court, propre à la vue (1, 2, 3...), attribué une fois à la création et jamais
    # réassigné — sert à référencer un widget depuis un script sans l'id global (qui grossit
    # sans fin sur une installation avec beaucoup de vues), cf. `Pl.call_local`.
    local_no: int = Field(default=0)
    # Chaîne libre, pas un enum : un widget est un fichier côté frontend
    # (`lib/widgets/<kind>/`), donc en ajouter un ne doit coûter ni migration ni
    # valeur d'énumération — cf. CAHIER_DES_CHARGES.md §2 invariant 2, tâche R2.
    # Le backend ne connaît aucun type de widget ; un `kind` inconnu s'affiche
    # simplement comme non supporté dans l'éditeur.
    kind: str
    # Position/taille : selon le mode de la vue (grid: col/row/w/h, free: x/y/px_width/px_height).
    layout: dict = Field(default_factory=dict, sa_column=Column(JSON))
    style: dict = Field(default_factory=dict, sa_column=Column(JSON))
    view: "View" = Relationship(back_populates="widgets")
    # Déclencheurs externes (ex. un pad physique MIDI, une adresse OSC) — plusieurs par widget
    # depuis R3, contre un unique champ `midi_binding` auparavant.
    bindings: list["Binding"] = Relationship(
        back_populates="widget",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    block_flow: Optional["BlockFlow"] = Relationship(
        back_populates="widget",
        sa_relationship_kwargs={"uselist": False, "cascade": "all, delete-orphan"},
    )
