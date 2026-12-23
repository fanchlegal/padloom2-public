import asyncio

from .. import recall
from ..block_values import settle

BLOCK = {
    "kind": "recall_scene",
    "label": "Rappeler une mémoire",
    "category": "Sortie",
    "fields": [
        {"key": "scene_id", "label": "Mémoire", "type": "ref", "entity": "scene", "default": None},
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    channels_by_device = recall.frames(ctx, config, pl)
    if channels_by_device is None:
        return "error"

    fade = float(config.get("fade") or 0)
    results = await asyncio.gather(  # fondus en parallèle
        *(pl.dmx.send(d, v, fade=fade) for d, v in channels_by_device.items()), return_exceptions=True
    )
    settle([r for r in results if not isinstance(r, ValueError)])  # ValueError : Device supprimé
    return "success"
