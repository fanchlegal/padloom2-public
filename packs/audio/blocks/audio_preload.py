BLOCK = {
    "kind": "audio_preload",
    "label": "Précharger audio",
    "category": "Sortie",
    "fields": [
        {
            "key": "file",
            "label": "Fichier",
            "type": "audio_file_select",
            "default": "",
            "hint": "Charge le fichier en mémoire : la prochaine lecture démarre sans délai.",
        },
    ],
    "outputs": ["default", "error"],
}


async def run(ctx, config, pl):
    file_path = config.get("file")
    if not file_path:
        ctx["audio_error"] = "Aucun fichier audio configuré"
        return "error"
    try:
        await pl.audio.preload(file_path)
    except Exception as exc:
        ctx["audio_error"] = str(exc)
        return "error"
    return "default"
