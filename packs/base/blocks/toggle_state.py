import runtime_state

BLOCK = {
    "kind": "toggle_state",
    "label": "Basculer état",
    "category": "Logique",
    "fields": [
        {
            "key": "key",
            "label": "Clé",
            "type": "text",
            "placeholder": "on",
            "default": "on",
            "hint": (
                "État on/off propre à ce widget (remis à zéro au redémarrage du serveur), pour "
                "composer un pad switch/toggle avec un bloc Couleur sur chaque branche."
            ),
        },
    ],
    "outputs": ["on", "off"],
}


async def run(ctx, config, pl):
    # État on/off par widget (runtime_state.toggle_widget_state), pour composer
    # un pad "switch" avec un bloc set_color sur chaque branche — pas de mode de
    # pad dédié en dur, cf. .dev/DECISIONS.md.
    widget_id = ctx.get("widget_id")
    if widget_id is None:
        return "off"
    key = config.get("key", "on")
    is_on = runtime_state.toggle_widget_state(widget_id, key)
    return "on" if is_on else "off"
