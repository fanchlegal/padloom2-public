import asyncio

from packs.dmx import state as console_state
from .. import entities as domain_entities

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
    scene = domain_entities.scene(pl.session, config.get("scene_id"))
    if scene is None:
        ctx["recall_scene_error"] = f"Scene {config.get('scene_id')} introuvable"
        return "error"

    if console_state.is_blind():
        # Mode aveugle : la scène est chargée dans le Programmeur (pour la retoucher puis
        # l'enregistrer ou l'appliquer), la sortie n'est pas touchée.
        for entry in scene.entries:
            console_state.blind_write(entry["device_id"], entry["channel"], entry["value"])
        return "success"

    channels_by_device: dict[int, dict[int, int]] = {}
    for entry in scene.entries:
        channels_by_device.setdefault(entry["device_id"], {})[entry["channel"]] = entry["value"]

    fade = float(config.get("fade") or 0)

    async def send(device_id: int, channel_values: dict[int, int]) -> None:
        try:
            await pl.dmx.send(device_id, channel_values, fade=fade)
        except ValueError:
            pass  # Device supprimé — best-effort, comme l'ancien handler.

    await asyncio.gather(*(send(d, v) for d, v in channels_by_device.items()))  # fondus en parallèle

    return "success"
