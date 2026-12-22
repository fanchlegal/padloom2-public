from .. import surtitles

BLOCK = {
    "kind": "surtitle_next",
    "label": "Surtitre suivant",
    "category": "Sortie",
    "fields": [
        {
            "key": "liste",
            "label": "Liste",
            "type": "ref",
            "entity": "surtitres",
            "default": None,
            "hint": "Les listes s'écrivent dans Déclarer → Surtitres. Après le dernier, plus rien à l'écran.",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    return surtitles.press(ctx, surtitles.forward, pl.session, config.get("liste"))
