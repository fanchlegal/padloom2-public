"""Le niveau du fader n° X, quelle que soit la mémoire qu'on lui a donnée.

Jumeau de `submaster`, qui vise une mémoire fixée à la construction de la vue. Ici c'est le
**fader** qui est fixe et la mémoire qui change, au gré du pad qu'on touche au-dessus.
Deux briques plutôt qu'un champ qui choisirait entre les deux (invariant 3).
"""

from .. import faders, submasters

BLOCK = {
    "kind": "submaster_slot",
    "label": "Niveau du fader (mémoire donnée)",
    "category": "Sortie",
    "fields": [
        {"key": "slot", "label": "Fader n°", "type": "number", "default": 1},
        {
            "key": "source",
            "label": "Niveau",
            "type": "select",
            "options": ["v", "fixed"],
            "option_labels": {"v": "Fader (valeur du widget)", "fixed": "Valeur fixe"},
            "default": "v",
            "hint": (
                "Monte la mémoire donnée à ce fader par « Donner une mémoire à un fader ». En "
                "valeur fixe, sert de flash : 100 % à l'appui, 0 % au relâchement."
            ),
        },
        {"key": "level", "label": "Niveau (%)", "type": "number", "default": 100},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    slot = int(config.get("slot") or 1)
    scene_id = submasters.assigned(slot)
    if scene_id is None:
        ctx["submaster_slot_error"] = f"Aucune mémoire donnée au fader {slot}"
        return "error"

    if config.get("source", "v") == "fixed":
        level = float(config.get("level") if config.get("level") is not None else 100) / 100
    else:
        level = float(ctx.get("v", 0))
    try:
        await submasters.set_level(pl, scene_id, level)
        if config.get("source", "v") == "fixed":
            await faders.show(pl.session)
    except (TypeError, ValueError) as exc:
        ctx["submaster_slot_error"] = str(exc)
        return "error"
    return "success"
