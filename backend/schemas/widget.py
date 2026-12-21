from pydantic import BaseModel, ConfigDict, Field

from schemas.binding import BindingRead

class WidgetCreate(BaseModel):
    view_id: int
    kind: str
    layout: dict = Field(default_factory=dict)
    style: dict = Field(default_factory=dict)
    # Pour recréer un widget supprimé à l'identique (annuler dans l'éditeur de vue) : son numéro
    # local d'origine, ignoré s'il est déjà pris dans la vue. Ses déclencheurs se recréent à part
    # (POST /api/bindings), la table `binding` étant indépendante depuis R3.
    local_no: int | None = None


class WidgetUpdate(BaseModel):
    kind: str | None = None
    layout: dict | None = None
    style: dict | None = None


class WidgetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    view_id: int
    local_no: int
    kind: str
    layout: dict
    style: dict
    # Les déclencheurs externes du widget, lus avec lui pour éviter un aller-retour de plus
    # à l'affichage d'une vue. Ils s'écrivent, eux, via /api/bindings.
    bindings: list["BindingRead"] = []


class MidiBindingOut(BaseModel):
    device_id: int
    message: str
    note: int | None = None
    controller: int | None = None
    channel: int
