BLOCK = {
    "kind": "panic",
    "label": "Panic (tout couper)",
    "category": "Sortie",
    "fields": [],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    await pl.panic()
    return "default"
