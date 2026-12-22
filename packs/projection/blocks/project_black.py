from .. import screen

BLOCK = {
    "kind": "project_black",
    "label": "Noir à l'écran",
    "category": "Sortie",
    "fields": [
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "0 = d'un coup. La suite du flow n'attend pas la fin du fondu. Le surtitre reste affiché.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    screen.show(None, float(config.get("fade", 1) or 0))
    return "default"
