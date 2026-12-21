"""Animer un rôle (dimmer, rouge…) sur une liste de projecteurs."""

from .. import entities as domain_entities
from ..effect_block import ANIMATION_FIELDS, NAME_FIELD, SHAPE_FIELD, start

BLOCK = {
    "kind": "effect_fixtures",
    "label": "Effet sur des projecteurs",
    "category": "Sortie",
    "fields": [
        NAME_FIELD,
        SHAPE_FIELD,
        {
            "key": "fixture_ids",
            "label": "Projecteurs",
            "type": "ref", "entity": "fixture", "multi": True,
            "default": [],
            "hint": "L'ordre de la liste est celui du chenillard.",
        },
        {
            "key": "role",
            "label": "Rôle animé",
            "type": "text",
            "default": "dimmer",
            "placeholder": "dimmer",
        },
        *ANIMATION_FIELDS,
    ],
    "outputs": ["success", "error"],
}


def _elements(config: dict, pl) -> list[tuple[int, int]]:
    role = config.get("role") or "dimmer"
    elements = []
    for fixture in domain_entities.fixtures_by_id(pl.session, config.get("fixture_ids") or []):
        channel = fixture.channel_of(role)
        if channel is not None:
            elements.append((fixture.device_id, channel))
    return elements


async def run(ctx, config, pl):
    return await start(ctx, config, pl, _elements)
