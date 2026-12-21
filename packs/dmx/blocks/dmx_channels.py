"""Écrire des numéros de canaux DMX sur un périphérique, tels quels."""

from ..block_values import fade, resolve_value

BLOCK = {
    "kind": "dmx_channels",
    "label": "Régler des canaux DMX",
    "category": "Sortie",
    "fields": [
        {
            "key": "device_id",
            "label": "Device",
            "type": "ref", "entity": "device",
            "filter": {"kind": ["dmx_artnet", "dmx_usb"]},
            "default": None,
        },
        {
            "key": "channels",
            "label": "Canaux",
            "type": "json",
            "columns": [
                {"key": "channel", "label": "Canal", "type": "number"},
                {"key": "source", "label": "Source", "type": "select", "options": ["fixed", "v", "x", "y"]},
                {"key": "value", "label": "Valeur", "type": "number"},
            ],
            "placeholder": '[{"channel": 1, "source": "fixed", "value": 255}]',
            "default": [{"channel": 1, "source": "fixed", "value": 255}],
            "hint": (
                "`channel` : le numéro de canal DMX. `source` : `fixed` avec une `value` 0-255, "
                "ou `v`/`x`/`y` pour suivre la valeur du widget."
            ),
        },
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    channel_values = {
        int(entry["channel"]): resolve_value(entry, ctx)
        for entry in config.get("channels", [])
        if "channel" in entry
    }
    try:
        await pl.dmx.send(config.get("device_id"), channel_values, fade=fade(config))
    except ValueError as exc:
        ctx["dmx_error"] = str(exc)
        return "error"
    return "success"
