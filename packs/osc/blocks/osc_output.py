from blocks.values import resolve_dollar

BLOCK = {
    "kind": "osc_output",
    "label": "Sortie OSC",
    "category": "Sortie",
    "fields": [
        {
            "key": "device_id",
            "label": "Device",
            "type": "ref", "entity": "device",
            "filter": {"kind": ["osc"]},
            "default": None,
        },
        {"key": "address", "label": "Adresse OSC", "type": "text", "placeholder": "/cue/1", "default": "/"},
        {
            "key": "args",
            "label": 'Arguments (JSON, "$v" lit le contexte)',
            "type": "json",
            "default": [],
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    address = config.get("address", "/")
    args = [resolve_dollar(arg, ctx) for arg in config.get("args", [])]
    try:
        pl.osc.send(config.get("device_id"), address, args)
    except ValueError as exc:
        ctx["osc_error"] = str(exc)
        return "error"
    return "success"
