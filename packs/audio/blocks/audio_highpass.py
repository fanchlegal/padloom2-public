BLOCK = {
    "kind": "audio_highpass",
    "label": "Passe-haut au fader (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Filtre la lecture en cours sur ce groupe — sans effet si rien n'y joue. "
            "Se cumule avec le passe-bas : les deux ensemble font un passe-bande.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    """L'ouverture du filtre EST la valeur du déclencheur (`ctx["v"]`, 0..1) : fader en haut,
    rien n'est filtré ; fader en bas, le grave a disparu. Même convention que le passe-bas, pour
    qu'un fader poussé vers le haut veuille toujours dire « laisse passer »."""
    try:
        opening = max(0.0, min(1.0, float(ctx.get("v", 1))))
    except (TypeError, ValueError):
        opening = 1.0
    pl.audio.set_highpass(config.get("channel", "principal"), opening)
    return "default"
