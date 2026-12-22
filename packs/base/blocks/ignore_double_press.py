import time

BLOCK = {
    "kind": "ignore_double_press",
    "label": "Ignorer un double appui",
    "category": "Logique",
    "fields": [
        {
            "key": "seconds",
            "label": "Pendant (secondes)",
            "type": "number",
            "min": 0,
            "default": 1,
            "hint": (
                "À poser juste après le déclencheur d'un pad. Le premier appui passe, ceux qui le suivent "
                "de moins de cette durée sortent par « ignored ». Pas pour un fader : ses mouvements "
                "seraient perdus."
            ),
        },
    ],
    "outputs": ["passed", "ignored"],
}


async def run(ctx, config, pl):
    """Un relâchement (`v = 0`) suit le sort de son appui, et dans le doute il passe : un « éteindre »
    de trop ne gêne personne, un « éteindre » avalé laisse un flash allumé."""
    seconds = float(config.get("seconds") or 0)
    if ctx.get("widget_id") is None:  # bloc joué par une séquence : personne n'appuie
        return "passed"

    # `ctx` est propre à UN appui. Deux blocs sur deux branches du même pad voient le même appui : le
    # second reprend la réponse du premier, sinon il le prendrait pour un double.
    key = f"ignore_double_press:{pl.current_widget_id}:{seconds}"
    if key in ctx:
        return ctx[key]

    # Aucun `await` d'ici au dernier `set` : c'est ce qui départage deux appuis simultanés.
    last, held = pl.state.get(key, (None, None))  # dernier appui passé, appui dont on attend le relâchement
    now = time.monotonic()
    if ctx.get("v") == 0:
        result = held or "passed"
        held = None
    elif last is None or now - last >= seconds:
        result = held = "passed"
        last = now
    else:
        result = "ignored"
        held = held or "ignored"  # le doigt encore posé d'un appui passé garde son relâchement
    pl.state.set(key, (last, held))
    ctx[key] = result
    return result
