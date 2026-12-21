"""Les types d'objets que ce pack déclare : projecteur, modèle de projecteur, mémoire.

Chacun est une ligne d'`Entity` (kind + blob `data`) ; ces dataclasses en sont la vue typée,
pour qu'un bloc écrive `fixture.channel_of("red")` et non `e.data["roles"]["red"]`. Le noyau
ne voit jamais que `Entity`.

Déplacé depuis `backend/domain_entities.py` et `backend/entity_sources.py` en R4.
"""

from dataclasses import dataclass, field
from typing import Iterable

from sqlmodel import Session, select

from errors import InvalidEntityError, NotFoundError
from models import Device, Entity


# --- lecture générique -------------------------------------------------------------


def rows(session: Session, kind: str, project_id: int | None = None) -> list[Entity]:
    query = select(Entity).where(Entity.kind == kind)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return list(session.exec(query).all())


def row(session: Session, kind: str, entity_id: int | None) -> Entity | None:
    """L'entité si elle existe **et** qu'elle est bien de ce `kind` — un id qui désigne une
    Scene ne doit pas se faire passer pour une Fixture maintenant qu'ils partagent la table."""
    if entity_id is None:
        return None
    entity = session.get(Entity, entity_id)
    return entity if entity is not None and entity.kind == kind else None


# --- projecteurs (pack dmx) --------------------------------------------------------


@dataclass(frozen=True)
class Fixture:
    id: int
    name: str
    project_id: int | None
    device_id: int
    base_channel: int
    roles: dict[str, int] = field(default_factory=dict)
    category: str | None = None

    @classmethod
    def of(cls, entity: Entity) -> "Fixture":
        d = entity.data
        return cls(
            id=entity.id,
            name=entity.name,
            project_id=entity.project_id,
            device_id=d.get("device_id"),
            base_channel=d.get("base_channel", 1),
            roles=d.get("roles") or {},
            category=d.get("category"),
        )

    def channel_of(self, role: str) -> int | None:
        """Canal DMX réel d'un rôle, ou None si ce projecteur ne l'a pas."""
        offset = self.roles.get(role)
        return None if offset is None else self.base_channel + offset


def fixture(session: Session, fixture_id: int | None) -> Fixture | None:
    entity = row(session, "fixture", fixture_id)
    return None if entity is None else Fixture.of(entity)


def fixtures(session: Session, project_id: int | None = None) -> list[Fixture]:
    return [Fixture.of(e) for e in rows(session, "fixture", project_id)]


def fixtures_by_id(session: Session, ids: Iterable[int]) -> list[Fixture]:
    found = (fixture(session, fixture_id) for fixture_id in ids)
    return [f for f in found if f is not None]


@dataclass(frozen=True)
class FixtureProfile:
    id: int
    name: str
    channel_count: int
    roles: dict[str, int] = field(default_factory=dict)
    category: str | None = None

    @classmethod
    def of(cls, entity: Entity) -> "FixtureProfile":
        d = entity.data
        return cls(
            id=entity.id,
            name=entity.name,
            channel_count=d.get("channel_count", 1),
            roles=d.get("roles") or {},
            category=d.get("category"),
        )


def fixture_profiles(session: Session) -> list[FixtureProfile]:
    # Bibliothèque globale, jamais scopée par projet (cf. DEC-66).
    return [FixtureProfile.of(e) for e in rows(session, "fixture_profile")]


# --- mémoires (pack dmx) -----------------------------------------------------------


@dataclass(frozen=True)
class Scene:
    id: int
    name: str
    project_id: int | None
    entries: list[dict] = field(default_factory=list)

    @classmethod
    def of(cls, entity: Entity) -> "Scene":
        return cls(
            id=entity.id,
            name=entity.name,
            project_id=entity.project_id,
            entries=entity.data.get("entries") or [],
        )


def scene(session: Session, scene_id: int | None) -> Scene | None:
    entity = row(session, "scene", scene_id)
    return None if entity is None else Scene.of(entity)


def scenes(session: Session, project_id: int | None = None) -> list[Scene]:
    return [Scene.of(e) for e in rows(session, "scene", project_id)]


def create_scene(session: Session, name: str, entries: list[dict], project_id: int) -> Scene:
    entity = Entity(kind="scene", name=name, project_id=project_id, data={"entries": entries})
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return Scene.of(entity)


def overwrite_scene(session: Session, scene_id: int, entries: list[dict]) -> Scene | None:
    """Remplace le contenu d'une mémoire existante, en lui gardant son nom. `None` si elle
    n'existe plus. Écrase, ne fusionne pas : c'est ce qu'on attend d'un « Record » sur une
    console — garder les canaux non touchés serait un « Update », donc une autre brique."""
    entity = row(session, "scene", scene_id)
    if entity is None:
        return None
    # `data` est une colonne JSON : SQLModel ne voit une mutation en place que si on réaffecte.
    entity.data = {**entity.data, "entries": entries}
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return Scene.of(entity)




# --- déclarations pour le registre du noyau ---


def _check_roles(roles: dict, channel_count: int | None) -> None:
    if any(int(offset) < 0 for offset in roles.values()):
        raise InvalidEntityError("Un décalage de canal ne peut pas être négatif")
    if channel_count is None:
        return
    for role, offset in roles.items():
        if int(offset) >= channel_count:
            raise InvalidEntityError(
                f"Le rôle « {role} » (décalage {offset}) dépasse les {channel_count} canaux du profil"
            )


def _validate_fixture(session: Session, data: dict) -> dict:
    device_id = data.get("device_id")
    if session.get(Device, device_id) is None:
        raise NotFoundError("Device", device_id)
    _check_roles(data.get("roles") or {}, None)
    return {
        "device_id": device_id,
        "base_channel": int(data.get("base_channel") or 1),
        "roles": data.get("roles") or {},
        "category": data.get("category"),
    }


def _validate_fixture_profile(session: Session, data: dict) -> dict:
    roles = data.get("roles") or {}
    # Absent : déduit des rôles (plus grand décalage + 1), comme l'ancien FixtureProfileCreate.
    channel_count = data.get("channel_count") or max((int(o) for o in roles.values()), default=0) + 1
    _check_roles(roles, channel_count)
    return {"channel_count": channel_count, "roles": roles, "category": data.get("category")}


def _validate_scene(session: Session, data: dict) -> dict:
    return {"entries": data.get("entries") or []}


# Grille du champ `roles` (un objet rôle -> décalage) : deux colonnes, la clé puis la valeur.
_ROLE_COLUMNS = [
    {"key": "role", "label": "Rôle", "type": "text"},
    {"key": "offset", "label": "Décalage", "type": "number"},
]
# Champs de `data`, dans le vocabulaire figé des champs de bloc (invariant 4) — c'est ce que
# le frontend rend pour donner une page d'édition à un kind qu'il ne connaît pas.
_FIXTURE_FIELDS = [
    {
        "key": "device_id",
        "label": "Périphérique",
        "type": "ref",
        "entity": "device",
        "filter": {"kind": ["dmx_artnet", "dmx_usb"]},
    },
    {"key": "base_channel", "label": "Canal de base", "type": "number", "default": 1, "min": 1, "max": 512},
    {
        "key": "roles",
        "label": "Rôles",
        "type": "json",
        "columns": _ROLE_COLUMNS,
        "default": {},
        "hint": "Décalage de chaque canal nommé par rapport au canal de base.",
    },
    {"key": "category", "label": "Catégorie", "type": "text", "placeholder": "PAR, Lyre…"},
]

_PROFILE_FIELDS = [
    {
        "key": "channel_count",
        "label": "Nombre de canaux",
        "type": "number",
        "min": 1,
        "max": 512,
        "hint": "Vide : déduit du plus grand décalage de rôle.",
    },
    {"key": "roles", "label": "Rôles", "type": "json", "default": {}, "columns": _ROLE_COLUMNS},
    {"key": "category", "label": "Catégorie", "type": "text"},
]

_SCENE_FIELDS = [
    {
        "key": "entries",
        "label": "Canaux enregistrés (JSON)",
        "type": "json",
        "default": [],
        "placeholder": '[{"device_id": 1, "channel": 5, "value": 200}]',
    },
]



def list_fixtures(session: Session, project_id: int | None) -> list[dict]:
    return [
        {
            "id": f.id,
            "name": f.name,
            "device_id": f.device_id,
            "base_channel": f.base_channel,
            "roles": f.roles,
            "category": f.category,
        }
        for f in fixtures(session, project_id)
    ]


def list_fixture_profiles(session: Session, project_id: int | None) -> list[dict]:
    return [
        {"id": p.id, "name": p.name, "channel_count": p.channel_count, "roles": p.roles, "category": p.category}
        for p in fixture_profiles(session)
    ]


def list_scenes(session: Session, project_id: int | None) -> list[dict]:
    return [
        {"id": s.id, "name": s.name, "entries": s.entries}
        for s in scenes(session, project_id)
    ]


