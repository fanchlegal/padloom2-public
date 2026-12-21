BLOCK = {
    "kind": "stop_all_sequences",
    "label": "Arrêter toutes les séquences",
    "category": "Sortie",
    "fields": [],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # Import local, comme `api.py` : ce module est chargé avec les blocs, qui importent `pl`.
    from packs.sequences import engine

    await engine.stop_all()
    return "default"
