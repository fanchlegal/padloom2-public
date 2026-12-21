import live
from models import View

BLOCK = {
    "kind": "switch_view",
    "label": "Changer de vue",
    "category": "Logique",
    "fields": [
        {"key": "target_view_id", "label": "Vue cible", "type": "ref", "entity": "view", "default": None},
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    target_view_id = config.get("target_view_id")
    if target_view_id is None:
        ctx["switch_view_error"] = "Aucune vue cible configurée"
        return "error"

    view = pl.session.get(View, target_view_id)
    if view is None:
        ctx["switch_view_error"] = f"Vue {target_view_id} introuvable"
        return "error"

    ctx["active_view_id"] = target_view_id

    # "modes = Vues" (cf. .dev/DECISIONS.md DEC-06) : changer de mode doit
    # changer ce qui s'affiche à l'écran — sans ce broadcast, le bloc
    # "réussissait" mais le Player restait affiché sur l'ancienne vue (cf.
    # .dev/BUGS.md BUG-004). C'est aussi CE broadcast, via la reconnexion WS
    # qu'il déclenche côté Player, qui met à jour quelle Vue est "active" pour
    # la résolution des liaisons MIDI physiques (cf. live.py::active_view_ids,
    # BUG-013) — plus besoin de le faire explicitement ici.
    await live.broadcast({"type": "view_changed", "view_id": target_view_id})

    return "success"
