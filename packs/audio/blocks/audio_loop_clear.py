BLOCK = {
    "kind": "audio_loop_clear",
    "label": "Boucle : désactiver",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "La lecture continue normalement au-delà de l'ancienne fin de boucle.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    pl.audio.loop_clear(config.get("channel", "principal"))
    return "default"
