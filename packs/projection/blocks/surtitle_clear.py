from .. import surtitles

BLOCK = {
    "kind": "surtitle_clear",
    "label": "Effacer le surtitre",
    "category": "Sortie",
    "fields": [],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    surtitles.clear()  # la place est gardée : le suivant reprend à la ligne d'après
    return "default"
