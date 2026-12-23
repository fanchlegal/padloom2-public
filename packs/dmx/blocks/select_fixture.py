from packs.dmx import state as console_state

BLOCK = {
    "kind": "select_fixture",
    "label": "Sélection projecteurs",
    "category": "Logique",
    "fields": [
        {
            "key": "fixture_ids",
            "label": "Projecteurs",
            "type": "ref", "entity": "fixture", "multi": True,
            "default": [],
            "hint": "Vide, avec le mode « Remplace » : plus aucun projecteur sélectionné.",
        },
        {
            "key": "mode",
            "label": "Mode",
            "type": "select",
            "options": ["replace", "add", "toggle"],
            "option_labels": {"replace": "Remplace", "add": "Ajoute", "toggle": "Bascule"},
            "default": "replace",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    fixture_ids = [int(fid) for fid in config.get("fixture_ids", [])]
    mode = config.get("mode", "replace")

    selected = console_state.select_fixtures(fixture_ids, mode)
    ctx["selected_fixture_ids"] = sorted(selected)

    return "default"
