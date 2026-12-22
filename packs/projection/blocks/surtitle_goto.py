from .. import surtitles

BLOCK = {
    "kind": "surtitle_goto",
    "label": "Aller au surtitre n°",
    "category": "Sortie",
    "fields": [
        {
            "key": "liste",
            "label": "Liste",
            "type": "ref",
            "entity": "surtitres",
            "default": None,
            "hint": "Les numéros se lisent dans Déclarer → Surtitres.",
        },
        {
            "key": "numero",
            "label": "Numéro",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "0 = revenir au début sans rien montrer : le suivant sera le premier.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    return surtitles.press(ctx, surtitles.go_to, pl.session, config.get("liste"), config.get("numero", 1))
