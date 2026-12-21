BLOCK = {
    "kind": "audio_delay",
    "label": "Écho au fader (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Met en écho la lecture en cours sur ce groupe — sans effet si rien n'y joue.",
        },
        {
            "key": "time_ms",
            "label": "Retard (ms)",
            "type": "number",
            "default": 375,
            "hint": "Le temps entre deux répétitions, de 1 à 2000 ms. 375 ms, c'est la croche "
            "pointée à 120 battements par minute.",
        },
        {
            "key": "feedback",
            "label": "Répétitions (%)",
            "type": "number",
            "default": 35,
            "hint": "Ce que chaque répétition garde de la précédente. 0 = une seule répétition, "
            "95 = une queue très longue. Plafonné à 95 : au-delà, l'écho ne redescend jamais.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    """La QUANTITÉ d'écho est la valeur du déclencheur (`ctx["v"]`, 0..1) : fader en bas, pas
    d'écho du tout ; fader en haut, les répétitions au plus fort. Le son sec passe toujours en
    entier — c'est un départ auxiliaire, pas un fondu entre sec et traité."""
    try:
        mix = max(0.0, min(1.0, float(ctx.get("v", 0))))
    except (TypeError, ValueError):
        mix = 0.0
    pl.audio.set_delay(
        config.get("channel", "principal"),
        mix,
        float(config.get("time_ms") or 375),
        (config.get("feedback", 35) or 0) / 100,
    )
    return "default"
