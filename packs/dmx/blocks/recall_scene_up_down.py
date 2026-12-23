"""Rappeler une mémoire avec deux temps : un pour les canaux qui montent, un pour ceux qui descendent.

Un seul fondu par périphérique, où chaque canal a son temps (`DmxApi._fade`), et non deux envois : les
canaux restent tenus jusqu'au bout du plus long. Le bloc dure donc toujours pareil, quoi qu'il y ait à
monter ou à descendre ce soir-là, et se reprend comme `recall_scene` (DEC-182).
"""

import asyncio

from models import Device

from .. import recall, table
from ..block_values import settle

BLOCK = {
    "kind": "recall_scene_up_down",
    "label": "Rappeler une mémoire (montée et descente)",
    "category": "Sortie",
    "fields": [
        {
            "key": "scene_id",
            "label": "Mémoire",
            "type": "ref",
            "entity": "scene",
            "default": None,
            "hint": (
                "Un temps pour ce qui monte, un autre pour ce qui descend. "
                "Avec un seul temps pour tout : « Rappeler une mémoire »."
            ),
        },
        {"key": "fade_up", "label": "Montée (s)", "type": "number", "default": 0},
        {"key": "fade_down", "label": "Descente (s)", "type": "number", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    channels_by_device = recall.frames(ctx, config, pl)
    if channels_by_device is None:
        return "error"

    up, down = (max(0.0, float(config.get(key) or 0)) for key in ("fade_up", "fade_down"))

    fades = []
    for device_id, channel_values in channels_by_device.items():
        device = pl.session.get(Device, device_id)
        if device is None or not device.kind.startswith("dmx"):
            continue  # périphérique supprimé : le reste de la mémoire sort quand même
        # Avant le général : sur la sortie assombrie, tout ce qui est déjà en place semblerait monter.
        now = dict(enumerate(table.asked(device_id), start=1))
        times = {ch: up if value > now.get(ch, 0) else down for ch, value in channel_values.items()}
        fades.append(pl.dmx._fade(device, channel_values, times, max(up, down)))

    settle(await asyncio.gather(*fades, return_exceptions=True))
    return "success"
