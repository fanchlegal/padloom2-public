import asyncio

BLOCK = {
    "kind": "audio_toggle",
    "label": "Lecture / Pause",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": (
                "Premier appui : lance la lecture. Appui suivant sur le même groupe : "
                "pause, puis reprise, en alternance — un seul pad pour les trois."
            ),
        },
        {
            "key": "start_at",
            "label": "Démarrer à (secondes)",
            "type": "number",
            "default": 0,
            "hint": "Position de départ au premier appui uniquement (sans effet sur pause/reprise).",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume de départ (au premier appui uniquement). Changeable en direct avec le "
            "bloc « Volume (audio) ».",
        },
    ],
    "outputs": ["on_start", "on_end", "paused", "resumed", "error"],
}


async def run(ctx, config, pl):
    channel = config.get("channel", "principal")
    status = pl.audio.status(channel)

    if status == "playing":
        pl.audio.pause(channel)
        return "paused"
    if status == "paused":
        pl.audio.resume(channel)
        return "resumed"

    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"

    # Même déroulé que audio_output : "on_start" pendant que la lecture continue
    # derrière, "on_end" une fois réellement terminée.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.play(
            file_path,
            channel=channel,
            mode="exclusive",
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
