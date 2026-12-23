BLOCK = {
    "kind": "submaster",
    "label": "Submaster (niveau d'une scène)",
    "category": "Sortie",
    "fields": [
        {
            "key": "scene_id",
            "label": "Mémoire",
            "type": "ref", "entity": "scene",
            "default": None,
        },
        {
            "key": "source",
            "label": "Niveau",
            "type": "select",
            "options": ["v", "fixed"],
            "option_labels": {"v": "Fader (valeur du widget)", "fixed": "Valeur fixe"},
            "default": "v",
            "hint": (
                "Sur un fader, règle l'intensité de la scène de 0 à 100 %. Plusieurs submasters se mélangent : "
                "un canal prend la plus haute des valeurs demandées. Les canaux qui ne sont pas de "
                "l'intensité (mode, pan, tilt…) ne sont pas mis à l'échelle."
            ),
        },
        {
            "key": "level",
            "label": "Niveau (%)",
            "type": "number",
            "default": 100,
            "show_if": {"field": "source", "equals": "fixed"},
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    from packs.dmx import faders, submasters

    scene_id = config.get("scene_id")

    try:
        if config.get("source", "v") == "fixed":
            level = float(config.get("level") if config.get("level") is not None else 100) / 100
        else:
            level = float(ctx.get("v", 0))
        await submasters.set_level(pl, scene_id, level)
        if config.get("source", "v") == "fixed":
            await faders.show(pl.session)
    except (TypeError, ValueError) as exc:
        ctx["submaster_error"] = str(exc)
        return "error"
    return "success"
