from packs.dmx import state as console_state

BLOCK = {
    "kind": "blind_apply",
    "label": "Aveugle : appliquer et sortir",
    "category": "Logique",
    "fields": [
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["live"],
}


async def run(ctx, config, pl):
    if not console_state.is_blind():
        return "live"  # pas entré en aveugle : rien à appliquer
    fade = float(config.get("fade") or 0)
    for device_id, channel_values in console_state.leave_blind(apply=True).items():
        try:
            await pl.dmx.send(device_id, channel_values, fade=fade)
        except ValueError:
            pass  # Device supprimé entre-temps
    return "live"
