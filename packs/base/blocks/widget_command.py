import live

BLOCK = {
    "kind": "widget_command",
    "label": "Commande widget",
    "category": "Logique",
    "fields": [
        {
            "key": "command",
            "label": "Commande",
            "type": "text",
            "placeholder": "set_remaining",
            "default": "",
            "hint": "Nom libre, interprété par le widget cible (ex. set_remaining pour Timer, "
            "add_item pour Checklist) — cf. docs/user-guide.md.",
        },
        {"key": "payload", "label": "Payload (JSON)", "type": "json", "default": {}},
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # Diffusion en direct uniquement (pas d'écriture en base), même philosophie que
    # set_color : cible toujours le widget courant (ctx["widget_id"]), pas un widget
    # arbitraire — pour viser un autre widget, passer par pl.call() sur SON flow.
    widget_id = ctx.get("widget_id")
    command = config.get("command")
    if widget_id is not None and command:
        await live.broadcast(
            {
                "type": "widget_command",
                "widget_id": widget_id,
                "command": command,
                "payload": config.get("payload") or {},
            }
        )
    return "default"
