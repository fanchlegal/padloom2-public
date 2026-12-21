from pydantic import BaseModel, ConfigDict, Field

from models.view import CanvasMode

from .widget import WidgetRead


class ViewCreate(BaseModel):
    name: str
    description: str | None = None
    canvas_mode: CanvasMode = CanvasMode.grid
    # Mêmes dimensions que l'accueil de l'interface : sans elles une vue en grille ne s'affiche pas (BUG-074).
    canvas_config: dict = Field(default_factory=lambda: {"cols": 8, "rows": 6, "cell_size": 100, "gap": 12})
    # None uniquement pour un modèle (is_template=True) — une vue réelle en a toujours un
    # (imposé par le service, pas ici : cf. services/views.py).
    project_id: int | None = None
    is_template: bool = False


class ViewUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    canvas_mode: CanvasMode | None = None
    canvas_config: dict | None = None
    init_script: str | None = None


class ViewSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    canvas_mode: CanvasMode
    widget_count: int
    project_id: int | None
    is_template: bool


class ViewRead(ViewSummary):
    canvas_config: dict
    init_script: str | None = None
    widgets: list[WidgetRead] = Field(default_factory=list)


class ViewDuplicateRequest(BaseModel):
    name: str
    project_id: int


class ViewDuplicateResponse(BaseModel):
    view: ViewRead
    warnings: list[str] = Field(default_factory=list)
