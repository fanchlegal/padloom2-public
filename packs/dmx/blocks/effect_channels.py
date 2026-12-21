"""Animer des numéros de canaux DMX d'un périphérique, sans passer par un projecteur."""

from ..effect_block import ANIMATION_FIELDS, NAME_FIELD, SHAPE_FIELD, start

BLOCK = {
    "kind": "effect_channels",
    "label": "Effet sur des canaux DMX",
    "category": "Sortie",
    "fields": [
        NAME_FIELD,
        SHAPE_FIELD,
        {
            "key": "device_id",
            "label": "Device",
            "type": "ref", "entity": "device",
            "filter": {"kind": ["dmx_artnet", "dmx_usb"]},
            "default": None,
        },
        {
            "key": "channels",
            "label": "Canaux",
            "type": "text",
            "placeholder": "1, 2, 5-8",
            "hint": "Numéros séparés par des virgules ; « 5-8 » = 5, 6, 7, 8. L'ordre est celui du chenillard.",
        },
        *ANIMATION_FIELDS,
    ],
    "outputs": ["success", "error"],
}


def _elements(config: dict, pl) -> list[tuple[int, int]]:
    from .. import effects  # à l'usage : `effects` importe `..api`, pas prêt au chargement du catalogue

    device_id = config.get("device_id")
    if device_id is None:
        raise ValueError("Aucun device choisi")
    return [(int(device_id), channel) for channel in effects.parse_channels(config.get("channels"))]


async def run(ctx, config, pl):
    return await start(ctx, config, pl, _elements)
