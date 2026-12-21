BLOCK = {
    "kind": "audio_eq_high",
    "label": "EQ aigu au bouton (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Règle l'aigu (plateau au-dessus de ~4 kHz) de la lecture en cours sur ce groupe — sans effet "
            "si rien n'y joue. Se cumule avec les autres bandes, les filtres, l'écho et la reverb.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    """Le gain EST la valeur du déclencheur (`ctx["v"]`, 0..1) : bouton au milieu, son intact ;
    à gauche la bande se creuse jusqu'à presque disparaître, à droite elle est poussée.
    Un déclencheur sans valeur (un pad) remet la bande à plat."""
    try:
        gain = max(0.0, min(1.0, float(ctx.get("v", 0.5))))
    except (TypeError, ValueError):
        gain = 0.5
    pl.audio.set_eq_high(config.get("channel", "principal"), gain)
    return "default"
