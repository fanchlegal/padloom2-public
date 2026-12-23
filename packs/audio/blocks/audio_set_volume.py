BLOCK = {
    "kind": "audio_set_volume",
    "label": "Volume (audio)",
    "category": "Sortie",
    "fields": [
        {
            "key": "channel",
            "label": "Groupe de lecture",
            "type": "ref", "entity": "audio_channel", "creatable": True,
            "default": "principal",
            "hint": "Change le volume de la lecture en cours sur ce groupe — sans effet si rien n'y joue. "
            "Des sons superposés suivent tous, dans la même proportion.",
        },
        {
            "key": "source",
            "label": "Source valeur",
            "type": "select",
            "options": ["fixed", "v"],
            "default": "fixed",
            "hint": "« v » = valeur du déclencheur (ctx['v'], 0..1) — pour piloter le volume en direct "
            "depuis un widget continu (ex. Slider), même principe que la sortie DMX en mode sélection.",
        },
        {
            "key": "volume",
            "label": "Volume (%)",
            "type": "number",
            "default": 100,
            "show_if": {"field": "source", "equals": "fixed"},
        },
        {
            "key": "fade",
            "label": "Fondu (s)",
            "type": "number",
            "default": 0,
            "hint": "0 = changement immédiat. Sinon le volume glisse jusqu'à la valeur sur cette durée.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    channel = config.get("channel", "principal")
    source = config.get("source", "fixed")
    if source == "v":
        try:
            volume = max(0.0, min(1.0, float(ctx.get("v", 0))))
        except (TypeError, ValueError):
            volume = 0.0
    else:
        volume = (config.get("volume", 100) or 0) / 100
    fade = float(config.get("fade") or 0)
    if fade > 0:
        await pl.audio.fade_volume(channel, volume, fade)
    else:
        pl.audio.set_volume(channel, volume)
    return "default"
