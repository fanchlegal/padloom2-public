from packs.dmx import state as console_state
from .. import entities as domain_entities

BLOCK = {
    "kind": "highlight",
    "label": "Highlight (repérer)",
    "category": "Sortie",
    "fields": [
        {
            "key": "action",
            "label": "Action",
            "type": "select",
            "options": ["on", "off"],
            "option_labels": {"on": "Allumer la sélection à fond", "off": "Rendre la lumière d'avant"},
            "default": "on",
            "hint": (
                "Met les projecteurs sélectionnés à pleine lumière (blanc) pour les repérer, sans toucher au "
                "Programmeur. Toucher un de leurs canaux ailleurs (fader, scène) lui rend la main."
            ),
        }
    ],
    "outputs": ["success", "error"],
}

# Rôles portés à fond : de quoi éclairer, quel que soit le type de projecteur.
_LIGHT_ROLES = ("dimmer", "red", "green", "blue", "white")


async def run(ctx, config, pl):
    from packs.dmx import effects

    if config.get("action", "on") == "off":
        await effects.stop("highlight")
        return "success"

    elements: list[tuple[int, int]] = []
    for fixture in domain_entities.fixtures_by_id(pl.session, sorted(console_state.get_selected_fixture_ids())):
        elements += [(fixture.device_id, fixture.channel_of(r)) for r in _LIGHT_ROLES if r in fixture.roles]
    if not elements:
        ctx["highlight_error"] = "Aucun projecteur sélectionné (ou sans canal de lumière)"
        return "error"
    try:
        await pl.effects.start("highlight", elements, shape="hold", hi=255)
    except ValueError as exc:
        ctx["highlight_error"] = str(exc)
        return "error"
    return "success"
