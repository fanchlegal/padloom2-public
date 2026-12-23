"""Donner une mémoire à un fader — l'assignation d'une console.

Une colonne de pads propose des mémoires ; celui qu'on touche devient ce que le fader du dessous
fait monter. Sans ça, un fader reste cloué à la mémoire choisie au moment où la vue a été posée.
"""

from .. import entities as domain_entities, faders, submasters

BLOCK = {
    "kind": "assign_scene",
    "label": "Donner une mémoire à un fader",
    "category": "Logique",
    "fields": [
        {"key": "scene_id", "label": "Mémoire", "type": "ref", "entity": "scene", "default": None},
        {
            "key": "slot",
            "label": "Fader n°",
            "type": "number",
            "default": 1,
            "hint": (
                "Le fader qui jouera cette mémoire. Le bloc « Niveau du fader » portant le même "
                "numéro la fait monter. La mémoire que ce fader jouait est ramenée à zéro."
            ),
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    scene = domain_entities.scene(pl.session, config.get("scene_id"))
    if scene is None:
        ctx["assign_scene_error"] = f"Mémoire {config.get('scene_id')} introuvable"
        return "error"
    await submasters.assign(pl, int(config.get("slot") or 1), scene.id)
    await faders.show(pl.session)
    ctx["assigned_scene_id"] = scene.id
    return "success"
