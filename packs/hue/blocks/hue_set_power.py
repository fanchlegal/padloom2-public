import httpx

BLOCK = {
    "kind": "hue_set_power",
    "label": "Allumer/éteindre Hue",
    "category": "Sortie",
    "fields": [
        {
            "key": "lights",
            "label": "Lampes",
            "type": "ref", "entity": "hue_light", "multi": True,
            "default": [],
        },
        {"key": "on", "label": "État", "type": "select", "options": ["on", "off"], "default": "on"},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    on = config.get("on", "on") == "on"
    try:
        for light_id in config.get("lights", []):
            await pl.hue.set_power(int(light_id), on)
    except (ValueError, httpx.HTTPError) as exc:
        ctx["hue_error"] = str(exc)
        return "error"
    return "success"
