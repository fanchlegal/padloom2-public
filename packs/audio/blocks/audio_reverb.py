BLOCK = {
    "kind": "audio_reverb",
    "label": "Reverb au fader (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Ajoute de la reverb à la lecture en cours sur ce groupe — sans effet si rien n'y joue.",
        },
        {
            "key": "size",
            "label": "Taille (%)",
            "type": "number",
            "default": 60,
            "hint": "La longueur de la queue. Plus c'est grand, plus elle traîne ; à 100 % elle "
            "s'éteint à peine.",
        },
        {
            "key": "damping",
            "label": "Amortissement (%)",
            "type": "number",
            "default": 30,
            "hint": "À quelle vitesse la queue perd ses aigus. 0 % = queue brillante et métallique, "
            "100 % = queue sourde, comme une pièce meublée.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    """La QUANTITÉ de reverb est la valeur du déclencheur (`ctx["v"]`, 0..1) : fader en bas, rien ;
    fader en haut, la reverb à son maximum. Le son sec passe toujours en entier."""
    try:
        mix = max(0.0, min(1.0, float(ctx.get("v", 0))))
    except (TypeError, ValueError):
        mix = 0.0
    pl.audio.set_reverb(
        config.get("channel", "principal"),
        mix,
        (config.get("size", 60) or 0) / 100,
        (config.get("damping", 50) or 0) / 100,
    )
    return "default"
