import asyncio

BLOCK = {
    "kind": "audio_output",
    "label": "Lecture audio",
    "category": "Sortie",
    "fields": [
        {"key": "file", "label": "Fichier", "type": "audio_file_select", "default": ""},
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": (
                "Pas une sortie matérielle : un nom de groupe. En mode exclusif, lancer ce bloc "
                "coupe toute lecture en cours sur le même groupe (utile pour enchaîner des cues "
                "sans les superposer). Différents groupes jouent en parallèle. La sortie matérielle "
                '(carte son) se règle une fois pour toutes dans « Sorties ».'
            ),
        },
        {"key": "mode", "label": "Mode", "type": "select", "options": ["exclusive", "layer"], "default": "exclusive"},
        {
            "key": "start_at",
            "label": "Démarrer à (secondes)",
            "type": "number",
            "default": 0,
            "hint": "0 = depuis le début. Pour reprendre un morceau à un endroit précis sans passer par un seek.",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "hint": "Volume de départ. Changeable en direct depuis n'importe quel pad avec le bloc "
            "« Volume (audio) ».",
        },
    ],
    "outputs": ["on_start", "on_end", "error"],
}


async def run(ctx, config, pl):
    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"

    channel = config.get("channel", "principal")
    mode = config.get("mode", "exclusive")
    start_at = config.get("start_at", 0) or 0

    # "on_start" est déclenché ici, pendant que la lecture continue derrière —
    # c'est ce qui permet une ambiance immédiate + des cues synchronisées via
    # des blocs Delay chaînés depuis cette même sortie (cf. .dev/DECISIONS.md
    # DEC-05/DEC-15). Rattachée au canal (via linked_task) : si ce canal est
    # coupé avant la fin (nouvelle lecture exclusive ou pl.audio.stop), les
    # cues encore en attente sont annulées avec la lecture.
    start_task = await pl.fire("on_start")
    try:
        await pl.audio.play(
            file_path,
            channel=channel,
            mode=mode,
            linked_task=start_task,
            widget_id=ctx.get("widget_id"),
            start_at=start_at,
            volume=(config.get("volume", 100) or 0) / 100,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"

    return "on_end"
