"""Ce que partagent les deux blocs qui rappellent une mémoire (`recall_scene`, `recall_scene_up_down`)."""

from . import entities as domain_entities
from . import state as console_state


def frames(ctx: dict, config: dict, pl) -> dict[int, dict[int, int]] | None:
    """Ce qu'il faut envoyer, par périphérique. `None` : mémoire introuvable, la raison est dans `ctx`.

    Mode aveugle : la mémoire est chargée dans le Programmeur (pour la retoucher puis l'enregistrer
    ou l'appliquer), la sortie n'est pas touchée. Il n'y a donc rien à envoyer."""
    scene = domain_entities.scene(pl.session, config.get("scene_id"))
    if scene is None:
        ctx["recall_scene_error"] = f"Scene {config.get('scene_id')} introuvable"
        return None

    if console_state.is_blind():
        for entry in scene.entries:
            console_state.blind_write(entry["device_id"], entry["channel"], entry["value"], recalled=True)
        return {}

    by_device: dict[int, dict[int, int]] = {}
    for entry in scene.entries:
        by_device.setdefault(entry["device_id"], {})[entry["channel"]] = entry["value"]
    return by_device
