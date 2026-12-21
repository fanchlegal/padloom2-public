BLOCK = {
    "kind": "effect_stop",
    "label": "Arrêter l'effet",
    "category": "Sortie",
    "fields": [
        {
            "key": "name",
            "label": "Nom",
            "type": "text",
            "default": "effet",
            "hint": "Nom de l'effet à arrêter. Vide = tous les effets.",
        },
        {
            "key": "at_end",
            "label": "À l'arrêt",
            "type": "select",
            "options": ["restore", "keep"],
            "option_labels": {"restore": "Revenir à la valeur d'avant", "keep": "Laisser la dernière valeur"},
            "default": "restore",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    restore = config.get("at_end", "restore") != "keep"
    name = config.get("name")
    if name:
        await pl.effects.stop(name, restore)
    else:
        await pl.effects.stop_all(restore)
    return "default"
