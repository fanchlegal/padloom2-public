BLOCK = {
    "kind": "audio_loop_mark_end",
    "label": "Boucle : marquer fin",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Active la boucle entre le début déjà marqué et la position actuelle.",
        },
    ],
    "outputs": ["activated", "ignored"],
}


async def run(ctx, config, pl):
    activated = pl.audio.loop_mark_end(config.get("channel", "principal"))
    return "activated" if activated else "ignored"
