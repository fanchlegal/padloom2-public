from pydantic import BaseModel, ConfigDict, Field


class BindingCreate(BaseModel):
    widget_id: int
    # Déclaré par un pack : "midi", "osc"... Le noyau ne valide pas la forme de `config`.
    kind: str = Field(min_length=1)
    config: dict = Field(default_factory=dict)


class BindingUpdate(BaseModel):
    config: dict | None = None


class BindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    widget_id: int
    kind: str
    config: dict
