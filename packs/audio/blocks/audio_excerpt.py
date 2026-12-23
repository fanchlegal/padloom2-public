import asyncio

BLOCK = {
    "kind": "audio_excerpt",
    "label": "Lecture d'un extrait",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Un son déjà en cours sur ce groupe est coupé net. Pour jouer l'extrait par-dessus, donne-lui un autre groupe.",
        },
        {
            "key": "start_at",
            "label": "Début (secondes)",
            "type": "number",
            "min": 0,
            "default": 0,
            "hint": "0 = le début du fichier. Les décimales sont permises : 62,5 pour 1 min 2 s et demie.",
        },
        {
            "key": "end_at",
            "label": "Fin (secondes)",
            "type": "number",
            "min": 0,
            "default": None,
            "hint": "Vide = la fin du fichier. Compté depuis le début du fichier, pas depuis le début de l'extrait.",
        },
        {
            "key": "plays",
            "label": "Nombre de lectures",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": "3 = l'extrait est joué trois fois de suite. 0 = sans fin, jusqu'à un « Arrêt audio ».",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume de départ. Changeable en direct avec le bloc « Volume (audio) ».",
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "min": 0,
            "default": 0,
            "hint": "Le son monte du silence au volume réglé sur cette durée, à la première lecture seulement. "
            "0 = tout de suite au volume.",
        },
    ],
    "outputs": ["on_start", "on_end", "error"],
}


async def run(ctx, config, pl):
    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"

    plays = config.get("plays")
    # Même déroulé que audio_output : "on_start" pendant que la lecture continue derrière, "on_end"
    # une fois la dernière lecture réellement terminée.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.play_excerpt(
            file_path,
            config.get("start_at") or 0,
            config.get("end_at"),
            1 if plays is None else plays,
            channel=config.get("channel", "principal"),
            linked_task=start_task,
            widget_id=ctx.get("widget_id"),
            volume=(config.get("volume", 100) or 0) / 100,
            fade=float(config.get("fade") or 0),
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"

    return "on_end"
