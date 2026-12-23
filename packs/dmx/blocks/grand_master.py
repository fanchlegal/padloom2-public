"""Niveau général de la sortie DMX — le 9e fader d'un APC mini (GRANDMASTER-01)."""

from .. import faders, grand_master

BLOCK = {
    "kind": "grand_master",
    "label": "Grand master (niveau général)",
    "category": "Sortie",
    "fields": [
        {
            "key": "source",
            "label": "Niveau",
            "type": "select",
            "options": ["v", "fixed"],
            "option_labels": {"v": "Fader (valeur du widget)", "fixed": "Valeur fixe"},
            "default": "v",
            "hint": (
                "Met à l'échelle TOUT ce qui sort en DMX — Programmeur, mémoires, submasters et "
                "effets compris. Baisser puis remonter rend la lumière d'avant. Les canaux qui ne "
                "sont pas de l'intensité (pan, tilt, mode…) ne sont pas touchés."
            ),
        },
        # Pas de `show_if` : un champ ne masque pas l'autre, et aucun des deux ne change ce que ce
        # bloc fait (invariant 3). Même convention {source, value} que les canaux.
        {"key": "level", "label": "Niveau (%)", "type": "number", "default": 100},
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    if config.get("source", "v") == "fixed":
        level = float(config.get("level") if config.get("level") is not None else 100) / 100
    else:
        level = float(ctx.get("v", 0))
    await grand_master.set_level(pl, level)
    if config.get("source", "v") == "fixed":
        await faders.show(pl.session)
    return "default"
