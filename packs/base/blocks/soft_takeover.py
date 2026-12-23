BLOCK = {
    "kind": "soft_takeover",
    "label": "Reprise douce d'un fader",
    "category": "Logique",
    "fields": [],
    "outputs": ["passed", "held"],
    # La sortie par où `ctx["v"]` ressort tel quel : un pack qui montre le niveau d'un fader peut
    # regarder derrière ce bloc sans connaître son nom (cf. `packs/dmx/faders.py`).
    "same_v_output": "passed",
}

# Deux crans et demi de MIDI : un fader usé s'arrête à 126 ou à 1, et ne rejoindrait jamais 1 ou 0.
_NEAR = 0.02


async def run(ctx, config, pl):
    """Laisse passer un contrôleur si la valeur à rejoindre est sur le chemin qu'il vient de faire.

    `ctx["previous_v"]` (où était le contrôle juste avant) n'est là que pour un fader ou un bouton
    rotatif physique, quel que soit le pack qui l'écoute. Pas besoin de savoir si la vue a changé : un
    fader qui n'a servi qu'ici était forcément à la dernière valeur passée, même s'il saute ensuite."""
    v = ctx.get("v")
    if pl.current_widget_id is None or not isinstance(v, (int, float)):
        return "passed"

    # Aucun `await` avant le dernier `set` : deux mouvements proches se suivent dans l'ordre.
    target = pl.state.get("fader_value", scope="widget")
    if "previous_v" in ctx and target is not None:
        before = v if ctx["previous_v"] is None else ctx["previous_v"]
        if not min(before, v) - _NEAR <= target <= max(before, v) + _NEAR:
            ctx["shown_v"] = target  # l'écran reste sur la valeur en place
            pl.state.set("fader_held", True, scope="widget")
            await pl.emit(command="fader_held", v=v)
            return "held"

    pl.state.set("fader_value", v, scope="widget")
    if pl.state.get("fader_held", False, scope="widget"):
        pl.state.set("fader_held", False, scope="widget")
        await pl.emit(command="fader_held", v=None)
    return "passed"
