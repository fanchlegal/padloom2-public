from .. import launch

BLOCK = {
    "kind": "project_video_black",
    "label": "Projeter une vidéo, puis noir",
    "category": "Sortie",
    "fields": [
        {
            "key": "video",
            "label": "Vidéo",
            "type": "ref",
            "entity": "files",
            "filter": {"media": ["video"]},
            "default": None,
            "hint": "Jouée une fois, puis l'écran passe au noir. Les vidéos s'importent dans Déclarer → Projection.",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "À l'arrivée de la vidéo, et vers le noir à la fin. 0 = d'un coup. La suite du flow n'attend ni l'un ni l'autre.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    return launch.video(ctx, config, "noir")
