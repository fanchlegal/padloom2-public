from .. import files, screen

BLOCK = {
    "kind": "project_image",
    "label": "Projeter une image",
    "category": "Sortie",
    "fields": [
        {
            "key": "image",
            "label": "Image",
            "type": "ref",
            "entity": "files",
            "filter": {"media": ["image"]},
            "default": None,
            "hint": "Les images s'importent dans Déclarer → Projection.",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "0 = d'un coup. La suite du flow n'attend pas la fin du fondu.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    image = config.get("image")
    if not image:
        ctx["projection_error"] = "Aucune image choisie"
        return "error"
    try:
        path, _ = files.find(str(image), files.IMAGE)
        url = files.url(path, files.IMAGE)
    except (files.FileMissing, OSError):
        ctx["projection_error"] = f"Image « {image} » introuvable"
        return "error"  # l'écran reste tel quel
    screen.show(url, float(config.get("fade", 1) or 0))
    return "success"
