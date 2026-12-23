BLOCK = {
    "kind": "audio_speed",
    "label": "Vitesse au fader (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Change la vitesse de la lecture en cours sur ce groupe, sans effet si rien n'y joue. "
            "La hauteur du son suit. Un nouveau son repart à la vitesse normale.",
        },
        {
            "key": "range",
            "label": "Course (± %)",
            "type": "number",
            "default": 8,
            "hint": "Fader au milieu : vitesse normale. En haut, plus vite de ce pourcentage ; en bas, plus lent. "
            "50 au plus.",
        },
    ],
    "outputs": ["default"],
}

# De chaque côté du milieu, la part de la course qui rend la vitesse normale : au doigt, on n'y tomberait jamais.
REST = 0.01


async def run(ctx, config, pl):
    try:
        offset = max(0.0, min(1.0, float(ctx.get("v", 0.5)))) - 0.5
    except (TypeError, ValueError):
        offset = 0.0
    amplitude = max(0.0, min(50.0, float(config.get("range") or 0))) / 100
    beyond = max(0.0, abs(offset) - REST) / (0.5 - REST)  # repart de zéro au bord : pas de vitesse sautée
    pl.audio.set_speed(config.get("channel", "principal"), 1 + amplitude * (beyond if offset > 0 else -beyond))
    return "default"
