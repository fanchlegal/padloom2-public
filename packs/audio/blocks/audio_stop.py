BLOCK = {
    "kind": "audio_stop",
    "label": "Arrêt audio",
    "category": "Sortie",
    "fields": [
        {"key": "channel", "label": "Groupe de lecture", "type": "ref", "entity": "audio_channel", "creatable": True, "default": "principal"},
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "default": 0,
            "hint": "0 = arrêt net. Sinon le volume descend à 0 sur cette durée, puis la lecture s'arrête.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # Coupe la lecture en cours sur ce canal et annule les tâches qui lui sont
    # rattachées (cues en attente via linked_task, cf. CAHIER_DES_CHARGES.md §6.4
    # et .dev/DECISIONS.md DEC-05). Idempotent : rien à faire si le canal est déjà
    # inactif.
    channel = config.get("channel", "principal")
    fade = float(config.get("fade") or 0)
    if fade > 0:
        await pl.audio.fade_out(channel, fade)
    else:
        pl.audio.stop(channel)
    return "default"
