"""Corriger une mémoire : n'y changer que ce qu'on vient de retoucher, et garder tout le reste.

Le « Update » d'une console, à côté du « Record » de `record_into_scene` (DEC-91). Le geste : rappeler
la mémoire, retoucher un projecteur, appuyer. Les canaux touchés sont ceux des deux blocs
d'enregistrement, moins ceux que plus rien ne rattache à ce geste : les marqueurs survivent à un
rappel, et une retouche abandonnée finirait dans une mémoire qu'on croit n'avoir changée qu'à un
endroit (DEC-179).
"""

from .. import entities as domain_entities
from .. import grand_master, table
from .. import state as console_state
from ..api import _fade_owner

BLOCK = {
    "kind": "correct_scene",
    "label": "Corriger une mémoire",
    "category": "Logique",
    "fields": [
        {
            "key": "scene_id",
            "label": "Mémoire",
            "type": "ref",
            "entity": "scene",
            "default": None,
            "hint": (
                "Ne change dans cette mémoire que les canaux retouchés, et garde tous les autres. "
                "Pour remplacer tout son contenu : « Enregistrer dans une mémoire »."
            ),
        },
    ],
    "outputs": ["success", "error"],
}


def _retouched() -> list[dict]:
    """Les canaux retouchés dont la valeur est encore en place.

    « En place » : ce que le canal vaut avant le général ou, s'il bouge, là où il sera rendu (cible du
    fondu, valeur d'avant l'effet ou d'avant la table lumière). En mode aveugle, une valeur préparée
    n'est pas sortie : il n'y a rien à comparer."""
    before_table = table.held()
    kept = []
    for entry in console_state.retouched_entries():
        key = device_id, channel = entry["device_id"], entry["channel"]
        if not console_state.is_prepared_blind(device_id, channel):
            value = grand_master.requested(device_id).get(channel)
            value = _fade_owner.get(key, {}).get(key, value)
            value = before_table.get(device_id, {}).get(channel, value)
            if value != entry["value"]:
                continue
        kept.append(entry)
    return kept


async def run(ctx, config, pl):
    scene = domain_entities.scene(pl.session, config.get("scene_id"))
    if scene is None:
        ctx["correct_scene_error"] = f"Mémoire {config.get('scene_id')} introuvable"
        return "error"

    retouched = _retouched()
    if not retouched:
        ctx["correct_scene_error"] = "Aucun canal retouché : la mémoire n'a pas changé"
        return "error"

    entries = {(e["device_id"], e["channel"]): e for e in [*scene.entries, *retouched]}
    domain_entities.overwrite_scene(pl.session, scene.id, list(entries.values()))

    # Mêmes marqueurs que `record_scene` : on remet "touché" à zéro, jamais les valeurs DMX.
    console_state.clear_touched()
    ctx["recorded_scene_id"] = scene.id
    return "success"
