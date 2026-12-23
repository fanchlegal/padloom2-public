import asyncio

BLOCK = {
    "kind": "audio_fade_in",
    "label": "Lecture en fondu",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Un son déjà en cours sur ce groupe est coupé net. Pour le faire descendre pendant que celui-ci monte, prends « Fondu enchaîné (audio) ».",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "default": 3,
            "hint": "Le son monte du silence au volume réglé sur cette durée. 0 = tout de suite au volume.",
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
        await pl.audio.fade_in(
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
