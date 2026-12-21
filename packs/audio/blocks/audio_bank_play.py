import asyncio

BLOCK = {
    "kind": "audio_bank_play",
    "label": "Lecture (banque de chansons)",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": (
                "Un pad par chanson, exclusifs entre eux sur ce groupe : premier appui = "
                "lecture depuis le début, appui sur CE pad en cours de lecture = pause puis reprise, "
                "appui sur un AUTRE pad = coupe et relance à 0. Toutes les chansons de la banque "
                "doivent partager le même groupe."
            ),
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume de départ. Changeable en direct avec le bloc « Volume (audio) ».",
        },
    ],
    "outputs": ["on_start", "on_end", "paused", "resumed", "error"],
}


async def run(ctx, config, pl):
    # Distingue "ce pad" de "un autre pad" via widget_id (pas juste channel), contrairement à
    # audio_toggle qui gère une seule piste par canal.
    channel = config.get("channel", "principal")
    widget_id = ctx.get("widget_id")
    same_pad = widget_id is not None and pl.audio.current_widget(channel) == widget_id
    status = pl.audio.status(channel)

    if same_pad and status == "playing":
        pl.audio.pause(channel)
        return "paused"
    if same_pad and status == "paused":
        pl.audio.resume(channel)
        return "resumed"

    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"

    # Toujours exclusif, toujours depuis 0 : coupe la chanson d'un autre pad comme un audio_output
    # normal — même déroulé "on_start pendant que la lecture continue" que audio_output/audio_toggle.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.play(
            file_path,
            channel=channel,
            mode="exclusive",
            linked_task=start_task,
            widget_id=widget_id,
            volume=(config.get("volume", 100) or 0) / 100,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"

    return "on_end"
