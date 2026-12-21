from blocks.values import resolve_dollar

BLOCK = {
    "kind": "midi_output",
    "label": "Sortie MIDI",
    "category": "Sortie",
    "fields": [
        {
            "key": "device_id",
            "label": "Device",
            "type": "ref", "entity": "device",
            "filter": {"kind": ["midi"]},
            "default": None,
        },
        {
            "key": "message",
            "label": "Message",
            "type": "select",
            "options": ["note_on", "note_off", "control_change", "program_change"],
            "default": "note_on",
        },
        {"key": "channel", "label": "Canal MIDI (0-15)", "type": "number", "default": 0},
        {"key": "note", "label": "Note (note_on/off)", "type": "number", "default": 60},
        {"key": "velocity", "label": 'Vélocité (ou "$v")', "type": "text", "default": 127},
        {"key": "controller", "label": "Contrôleur (CC)", "type": "number", "default": 1},
        {"key": "value", "label": 'Valeur (CC/program, ou "$v")', "type": "text", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    message_type = config.get("message", "note_on")
    channel = int(config.get("channel", 0))

    if message_type in ("note_on", "note_off"):
        note = int(config.get("note", 60))
        velocity = int(resolve_dollar(config.get("velocity", 127), ctx, scale=127))
        kwargs = {"channel": channel, "note": note, "velocity": velocity}
    elif message_type == "control_change":
        controller = int(config.get("controller", 1))
        value = int(resolve_dollar(config.get("value", 0), ctx, scale=127))
        kwargs = {"channel": channel, "control": controller, "value": value}
    elif message_type == "program_change":
        program = int(resolve_dollar(config.get("value", 0), ctx, scale=127))
        kwargs = {"channel": channel, "program": program}
    else:
        ctx["midi_error"] = f"Type de message MIDI inconnu : {message_type}"
        return "error"

    try:
        pl.midi.send(config.get("device_id"), message_type, **kwargs)
    except Exception as exc:
        ctx["midi_error"] = str(exc)
        return "error"

    return "success"
