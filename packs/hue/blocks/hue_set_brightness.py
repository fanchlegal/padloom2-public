import httpx

from blocks.values import resolve_dollar

BLOCK = {
    "kind": "hue_set_brightness",
    "label": "Régler la luminosité Hue",
    "category": "Sortie",
    "fields": [
        {
            "key": "lights",
            "label": "Lampes",
            "type": "ref", "entity": "hue_light", "multi": True,
            "default": [],
        },
        {
            "key": "level",
            "label": 'Luminosité 0-1 ("$v" prend la valeur du geste, ex. un Fader)',
            "type": "json",
            "default": "$v",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    # Hue accepte 1-254 ; 0 est refusé par certains firmwares — la luminosité seule ne
    # doit pas éteindre la lampe, cf. hue_set_power pour l'allumage/extinction.
    bri = max(1, int(resolve_dollar(config.get("level", "$v"), ctx, scale=254)))
    try:
        for light_id in config.get("lights", []):
            await pl.hue.set_brightness(int(light_id), bri)
    except (ValueError, httpx.HTTPError) as exc:
        ctx["hue_error"] = str(exc)
        return "error"
    return "success"
