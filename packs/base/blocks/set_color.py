import live

BLOCK = {
    "kind": "set_color",
    "label": "Couleur du widget",
    "category": "Logique",
    "fields": [
        {
            "key": "color",
            "label": "Couleur",
            "type": "color",
            "default": "#3b82f6",
            "hint": "Diffusée en direct — le widget reprend sa couleur configurée au rechargement.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # Diffusion en direct uniquement (pas d'écriture en base) : la couleur repart
    # à celle configurée sur le widget (style.color) au prochain chargement de
    # page — même philosophie que dmx_state/widget_value, cf. .dev/DECISIONS.md.
    widget_id = ctx.get("widget_id")
    color = config.get("color")
    if widget_id is not None and color:
        await live.broadcast({"type": "widget_color", "widget_id": widget_id, "color": color})
    return "default"
