BLOCK = {
    "kind": "audio_seek",
    "label": "Sauter à (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Repositionne la lecture en cours sur ce groupe — sans effet si rien n'y joue.",
        },
        {"key": "seconds", "label": "Position (secondes)", "type": "number", "default": 0},
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    pl.audio.seek(config.get("channel", "principal"), config.get("seconds", 0) or 0)
    return "default"
