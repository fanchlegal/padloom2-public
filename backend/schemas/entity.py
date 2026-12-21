from pydantic import BaseModel, ConfigDict, Field


class EntityCreate(BaseModel):
    name: str = Field(min_length=1)
    # NULL pour une bibliothèque globale (les modèles de projecteur), sinon le projet.
    project_id: int | None = None
    data: dict = Field(default_factory=dict)


class EntityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    # `data` est remplacé en entier, jamais fusionné : un pack qui voudrait une mise à jour
    # partielle relit l'entité d'abord. Fusionner ferait d'une clé supprimée un cas
    # impossible à exprimer.
    data: dict | None = None


class EntityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    name: str
    project_id: int | None
    data: dict
