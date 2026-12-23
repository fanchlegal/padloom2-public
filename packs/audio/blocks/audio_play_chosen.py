import asyncio

BLOCK = {
    "kind": "audio_play_chosen",
    "label": "Lecture du son choisi",
    "category": "Sortie",
    "fields": [
        {
            "key": "file",
            "label": "Fichier de départ",
            "type": "audio_file_select",
            "default": "",
            "hint": "Joué tant qu'aucun son n'a été choisi. Sinon, c'est celui que le widget « Liste de sons » envoie "
            "(ou un script, dans ctx[\"file\"]).",
        },
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Le son choisi remplace celui qui joue sur ce groupe.",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume de départ. Changeable en direct avec le bloc « Volume (audio) ».",
        },
    ],
    "outputs": ["on_start", "on_end", "error"],
}


async def run(ctx, config, pl):
    file_path = ctx.get("file") or config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun son choisi"
        return "error"

    # Même déroulé que audio_output : "on_start" pendant que la lecture continue derrière.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.play(
            file_path,
            channel=config.get("channel", "principal"),
            linked_task=start_task,
            widget_id=ctx.get("widget_id"),
            volume=(config.get("volume", 100) or 0) / 100,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"

    return "on_end"
