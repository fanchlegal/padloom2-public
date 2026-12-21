from errors import NotFoundError

BLOCK = {
    "kind": "trigger_widget",
    "label": "Déclencher un widget",
    "category": "Logique",
    "fields": [
        {
            "key": "widget_id",
            "label": "Widget",
            "type": "ref",
            "entity": "widget",
            "default": None,
            "hint": "Exécute le flow de ce widget comme si on l'avait touché.",
        },
        {
            "key": "v",
            "label": "Valeur",
            "type": "number",
            "min": 0,
            "max": 1,
            "default": None,
            "hint": "Vide : un appui. Rempli : comme si on avait mis le fader à cette valeur (0 à 1) ; le fader bouge à l'écran.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # Id global (le kind d'entité `widget` liste tous les widgets du projet) : ce bloc tourne
    # aussi sans vue courante, posé sur une séquence. `pl.run_widget` ne diffuse pas
    # `widget_triggered` : rejouer un appui enregistré ne s'enregistre pas lui-même.
    widget_id = config.get("widget_id")
    if widget_id is None:
        raise ValueError("Aucun widget choisi")
    value = config.get("v")
    context = {} if value in (None, "") else {"v": float(value)}
    try:
        if context:
            # Le fader suit à l'écran. Avant le flow, qu'un fondu ne retarde pas l'affichage.
            # `from_block` : l'enregistreur de séquence ne prend pas ce rejeu pour un geste.
            await pl.emit_raw(
                {"type": "widget_value", "widget_id": int(widget_id), "v": context["v"], "from_block": True}
            )
        await pl.run_widget(int(widget_id), None, context)
    except NotFoundError:
        raise ValueError(f"Le widget {widget_id} n'existe plus") from None
    return "default"
