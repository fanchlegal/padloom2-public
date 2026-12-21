BLOCK = {
    "kind": "delay",
    "label": "Delay",
    "category": "Logique",
    "fields": [
        {"key": "seconds", "label": "Secondes", "type": "number", "default": 1},
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    await pl.wait(float(config.get("seconds", 0)))
    return "default"
