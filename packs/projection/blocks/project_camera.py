from .. import screen

BLOCK = {
    "kind": "project_camera",
    "label": "Projeter la caméra",
    "category": "Sortie",
    "fields": [
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "0 = d'un coup. La caméra est celle de l'ordinateur qui projette, sans son. "
            "À préparer avant, dans la page de l'écran : touche C, tenue deux secondes.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    screen.camera(float(config.get("fade", 1) or 0))
    return "default"
