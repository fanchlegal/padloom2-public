def resolve_dollar(value, ctx: dict, scale: float | None = None):
    """Résout la convention "$clé" (lit ctx[clé]) utilisée par plusieurs blocs de
    sortie (osc_output, midi_output). Sans `scale`, la valeur du contexte est
    renvoyée telle quelle (ex. adresse OSC) ; avec `scale`, elle est d'abord
    normalisée 0..1 puis mise à l'échelle (ex. $v -> 0..127 pour MIDI).
    """
    if isinstance(value, str) and value.startswith("$"):
        raw = ctx.get(value[1:], 0)
        if scale is None:
            return raw
        try:
            normalized = max(0.0, min(1.0, float(raw)))
        except (TypeError, ValueError):
            normalized = 0.0
        return round(normalized * scale)
    return value
