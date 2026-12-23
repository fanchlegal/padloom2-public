"""Régler le Nième rôle des projecteurs sélectionnés.

Jumeau de `dmx_roles`, qui vise un rôle par son NOM. Ici c'est la **position** qui est fixe : le
fader n° 3 règle le troisième rôle du projecteur choisi, quel qu'il soit. C'est ce qui permet à
huit faders de servir un PC LED (rouge, vert, bleu, blanc, ambre, UV) puis un laser (pan, tilt,
zoom…) sans rien reconfigurer.
"""

import asyncio

from .. import entities as domain_entities, roles_ui, state as console_state
from ..block_values import resolve_value, settle

BLOCK = {
    "kind": "dmx_role_index",
    "label": "Régler le Nième rôle de la sélection",
    "category": "Sortie",
    "fields": [
        {
            "key": "index",
            "label": "Rôle n°",
            "type": "number",
            "default": 1,
            "hint": (
                "1 = le premier rôle du projecteur sélectionné, dans l'ordre où « Afficher les "
                "rôles » les nomme. Rien ne se passe si le projecteur en a moins."
            ),
        },
        {"key": "source", "label": "Source", "type": "select", "options": ["v", "fixed"], "default": "v"},
        {"key": "value", "label": "Valeur (0-255)", "type": "number", "default": 255},
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    selected = console_state.get_selected_fixture_ids()
    if not selected:
        ctx["dmx_role_index_error"] = "Aucun projecteur sélectionné"
        return "error"

    index = max(1, int(config.get("index") or 1))
    value = resolve_value(config, ctx)
    fade = float(config.get("fade") or 0)
    blind = console_state.is_blind()

    channels_by_device: dict[int, dict[int, int]] = {}
    for fixture in domain_entities.fixtures_by_id(pl.session, sorted(selected)):
        roles = roles_ui.ordered_roles(fixture)
        if index > len(roles):
            continue  # ce projecteur a moins de rôles : ce fader ne le concerne pas
        channel = fixture.channel_of(roles[index - 1])
        if channel is None:
            continue
        channels_by_device.setdefault(fixture.device_id, {})[channel] = value
        if blind:
            console_state.blind_write(fixture.device_id, channel, value)
        else:
            console_state.set_programmer_value(fixture.device_id, channel, value)

    if not channels_by_device:
        ctx["dmx_role_index_error"] = f"Aucun projecteur sélectionné n'a un rôle n° {index}"
        return "error"

    if blind:
        return "success"  # Programmeur seul : la sortie n'est pas touchée, comme `dmx_roles`

    results = await asyncio.gather(  # fondus en parallèle
        *(pl.dmx.send(d, v, fade=fade) for d, v in channels_by_device.items()), return_exceptions=True
    )
    try:
        settle(results)
    except ValueError as exc:  # Device supprimé entre-temps
        ctx["dmx_role_index_error"] = str(exc)
        return "error"
    return "success"
