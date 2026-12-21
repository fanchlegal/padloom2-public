"""Le type d'objet que ce pack déclare : une lampe Hue, choisie via la découverte en direct sur
le bridge. `rows`/`row` dupliqués d’un pack à l’autre — un pack n'importe jamais
un autre pack (§3.2)."""

from dataclasses import dataclass

from sqlmodel import Session, select

from errors import NotFoundError
from models import Device, Entity


def rows(session: Session, kind: str, project_id: int | None = None) -> list[Entity]:
    query = select(Entity).where(Entity.kind == kind)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return list(session.exec(query).all())


def row(session: Session, kind: str, entity_id: int | None) -> Entity | None:
    if entity_id is None:
        return None
    entity = session.get(Entity, entity_id)
    return entity if entity is not None and entity.kind == kind else None


@dataclass(frozen=True)
class Light:
    id: int
    name: str
    project_id: int | None
    device_id: int
    light_id: str  # l'identifiant Hue de la lampe (clé numérique du bridge, en chaîne)

    @classmethod
    def of(cls, entity: Entity) -> "Light":
        d = entity.data
        return cls(
            id=entity.id,
            name=entity.name,
            project_id=entity.project_id,
            device_id=d.get("device_id"),
            light_id=d.get("light_id", ""),
        )


def light(session: Session, light_entity_id: int | None) -> Light | None:
    entity = row(session, "hue_light", light_entity_id)
    return None if entity is None else Light.of(entity)


def lights(session: Session, project_id: int | None = None) -> list[Light]:
    return [Light.of(e) for e in rows(session, "hue_light", project_id)]


def list_lights(session: Session, project_id: int | None) -> list[dict]:
    return [
        {"id": l.id, "name": l.name, "device_id": l.device_id, "light_id": l.light_id}
        for l in lights(session, project_id)
    ]


def validate_light(session: Session, data: dict) -> dict:
    device_id = data.get("device_id")
    device = session.get(Device, device_id)
    if device is None:
        raise NotFoundError("Device", device_id)
    if device.kind != "hue_bridge":
        raise ValueError(f"Device {device_id} n'est pas un bridge Hue (kind={device.kind})")
    light_id = str(data.get("light_id") or "").strip()
    if not light_id:
        raise ValueError("Identifiant de lampe manquant")
    return {"device_id": device_id, "light_id": light_id}


LIGHT_FIELDS = [
    {
        "key": "device_id",
        "label": "Bridge",
        "type": "ref",
        "entity": "device",
        "filter": {"kind": ["hue_bridge"]},
    },
    {
        "key": "light_id",
        "label": "Identifiant Hue",
        "type": "text",
        "placeholder": "1",
        "hint": "La clé numérique de la lampe sur le bridge — utilise plutôt « Parcourir le bridge ».",
    },
]
