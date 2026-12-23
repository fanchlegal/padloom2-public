import asyncio

BLOCK = {
    "kind": "audio_crossfade",
    "label": "Fondu enchaîné (audio)",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Le son en cours sur ce groupe descend pendant que le nouveau monte, puis s'arrête. Si rien ne joue, le nouveau son monte seul.",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "default": 3,
            "hint": "Durée pendant laquelle les deux sons se croisent. 0 = passage net.",
        },
        {
            "key": "start_at",
            "label": "Démarrer à (secondes)",
            "type": "number",
            "default": 0,
            "hint": "0 = depuis le début du fichier.",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume atteint à la fin du fondu. Changeable en direct, même pendant le fondu, avec "
            "le bloc « Volume (audio) ».",
        },
    ],
    "outputs": ["on_start", "on_end", "error"],
}


async def run(ctx, config, pl):
    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"

    # Même déroulé que audio_output : "on_start" pendant que la lecture continue derrière, "on_end"
    # une fois réellement terminée.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.crossfade(
            file_path,
            float(config.get("fade", 3) or 0),
            channel=config.get("channel", "principal"),
            linked_task=start_task,
            widget_id=ctx.get("widget_id"),
            start_at=config.get("start_at", 0) or 0,
            volume=(config.get("volume", 100) or 0) / 100,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"

    return "on_end"
