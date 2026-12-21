from datetime import datetime

from packs.dmx import state as console_state
from .. import entities as domain_entities

BLOCK = {
    "kind": "record_scene",
    "label": "Enregistrer une mémoire",
    "category": "Logique",
    "fields": [
        {
            "key": "name",
            "label": "Nom (optionnel)",
            "type": "text",
            "placeholder": "Bleu nuit",
            "default": "",
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    entries = console_state.touched_entries()
    if not entries:
        ctx["record_scene_error"] = "Aucun canal touché depuis le dernier enregistrement"
        return "error"

    name = config.get("name") or f"Scène {datetime.now():%H:%M:%S}"
    # project_id vient de la Vue qui a déclenché ce bloc (injecté au trigger, cf.
    # routers/block_flows.py et midi_dispatch.py) — sans ça, toute Scene enregistrée en direct
    # atterrirait dans le projet par défaut (id=1) quel que soit le projet réellement actif.
    project_id = ctx.get("project_id") or 1
    scene = domain_entities.create_scene(pl.session, name, entries, project_id)

    # Les marqueurs "touché" sont réinitialisés, pas les valeurs DMX en sortie —
    # cf. CAHIER_DES_CHARGES.md §6.6 et .dev/DECISIONS.md DEC-06.
    console_state.clear_touched()

    ctx["recorded_scene_id"] = scene.id
    return "success"
