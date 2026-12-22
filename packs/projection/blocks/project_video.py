from .. import launch

BLOCK = {
    "kind": "project_video",
    "label": "Projeter une vidéo",
    "category": "Sortie",
    "fields": [
        {
            "key": "video",
            "label": "Vidéo",
            "type": "ref",
            "entity": "files",
            "filter": {"media": ["video"]},
            "default": None,
            "hint": "Jouée une fois ; sa dernière image reste à l'écran. Les vidéos s'importent dans Déclarer → Projection.",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "Image et son. 0 = d'un coup. La suite du flow n'attend ni le fondu, ni la fin de la vidéo.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    return launch.video(ctx, config, "garde")
