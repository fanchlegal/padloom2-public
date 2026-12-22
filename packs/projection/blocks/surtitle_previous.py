from .. import surtitles

BLOCK = {
    "kind": "surtitle_previous",
    "label": "Surtitre précédent",
    "category": "Sortie",
    "fields": [
        {
            "key": "liste",
            "label": "Liste",
            "type": "ref",
            "entity": "surtitres",
            "default": None,
            "hint": "Après « Effacer le surtitre », remet celui qu'on vient d'effacer.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    return surtitles.press(ctx, surtitles.back, pl.session, config.get("liste"))
