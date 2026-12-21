BLOCK = {
    "kind": "audio_lowpass",
    "label": "Passe-bas au fader (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Filtre la lecture en cours sur ce groupe — sans effet si rien n'y joue.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    """L'ouverture du filtre EST la valeur du déclencheur (`ctx["v"]`, 0..1) : fader en haut,
    rien n'est filtré ; fader en bas, il ne reste que le grave. Pas de champ « valeur fixe » ni
    de champ qui choisirait entre les deux — ce serait deux briques dans une (invariant 3)."""
    try:
        opening = max(0.0, min(1.0, float(ctx.get("v", 1))))
    except (TypeError, ValueError):
        opening = 1.0
    pl.audio.set_lowpass(config.get("channel", "principal"), opening)
    return "default"
