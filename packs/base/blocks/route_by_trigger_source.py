BLOCK = {
    "kind": "route_by_trigger_source",
    "label": "Selon l'origine",
    "category": "Logique",
    "fields": [],
    # "autre" attrape toute origine future (DMX-in/...) pas encore posée ici —
    # pas besoin de retoucher ce bloc à chaque nouveau type d'entrée (INPUTS-01).
    "outputs": ["http", "midi", "osc", "schedule", "autre"],
}


async def run(ctx, config, pl):
    source = ctx.get("trigger_source")
    if source in ("http", "midi", "osc", "schedule"):
        return source
    return "autre"
