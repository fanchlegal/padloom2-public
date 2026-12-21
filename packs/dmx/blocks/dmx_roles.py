"""Régler des projecteurs par le nom de leurs canaux (rouge, dimmer…) plutôt que par numéro.

Séparé de `dmx_channels` plutôt que réuni sous un champ « Cible » : deux briques qui font deux
choses différentes au monde, cf. CAHIER_DES_CHARGES.md §2 invariant 3.
"""

import asyncio

from packs.dmx import state as console_state

from .. import entities as domain_entities
from ..block_values import fade, resolve_value

BLOCK = {
    "kind": "dmx_roles",
    "label": "Régler des projecteurs",
    "category": "Sortie",
    "fields": [
        {
            "key": "fixture_ids",
            "label": "Projecteurs",
            "type": "ref", "entity": "fixture", "multi": True,
            "default": [],
            "hint": "Vide = les projecteurs sélectionnés par un pad « Sélection projecteurs ».",
        },
        {
            "key": "roles",
            "label": "Rôles à régler",
            "type": "json",
            "columns": [
                {"key": "role", "label": "Rôle", "type": "text"},
                {"key": "source", "label": "Source", "type": "select", "options": ["fixed", "v", "x", "y"]},
                {"key": "value", "label": "Valeur", "type": "number"},
            ],
            "default": [{"role": "red", "source": "fixed", "value": 255}],
            "placeholder": '[{"role": "red", "source": "v"}]',
            "hint": (
                "Un ou plusieurs canaux nommés réglés d'un coup. `role` : le nom du rôle tel que "
                "déclaré sur le projecteur (red, green, dimmer…). `source` : `fixed` avec une "
                "`value` 0-255, ou `v`/`x`/`y` pour suivre la valeur du widget."
            ),
        },
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    entries = [e for e in config.get("roles") or [] if e.get("role")]
    if not entries:
        ctx["dmx_error"] = "Aucun rôle configuré"
        return "error"

    selected_ids = {
        int(f) for f in config.get("fixture_ids") or []
    } or console_state.get_selected_fixture_ids()
    if not selected_ids:
        ctx["dmx_error"] = "Aucun projecteur choisi ni sélectionné"
        return "error"

    blind = console_state.is_blind()
    channels_by_device: dict[int, dict[int, int]] = {}
    for fixture in domain_entities.fixtures_by_id(pl.session, selected_ids):
        for entry in entries:
            channel = fixture.channel_of(entry["role"])
            if channel is None:
                continue
            value = resolve_value(entry, ctx)
            channels_by_device.setdefault(fixture.device_id, {})[channel] = value
            if blind:
                console_state.blind_write(fixture.device_id, channel, value)
            else:
                console_state.set_programmer_value(fixture.device_id, channel, value)

    if not channels_by_device:
        wanted = ", ".join(e["role"] for e in entries)
        ctx["dmx_error"] = f"Aucun des projecteurs n'a le rôle : {wanted}"
        return "error"

    if blind:
        return "success"  # Programmeur seul : la sortie n'est pas touchée (cf. DEC-68)

    async def send(device_id: int, device_channel_values: dict[int, int]) -> None:
        try:
            await pl.dmx.send(device_id, device_channel_values, fade=fade(config))
        except ValueError:
            pass  # Device supprimé entre la sélection et l'envoi — best-effort.

    await asyncio.gather(*(send(d, v) for d, v in channels_by_device.items()))
    return "success"
