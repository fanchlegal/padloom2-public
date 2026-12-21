BLOCK = {
    "kind": "audio_loop_mark_start",
    "label": "Boucle : marquer début",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "À appuyer pendant que ça joue, comme un looper — capture la position actuelle.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    pl.audio.loop_mark_start(config.get("channel", "principal"))
    return "default"
