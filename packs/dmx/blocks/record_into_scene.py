"""Enregistrer dans une mémoire qui existe déjà, au lieu d'en créer une de plus.

C'est ce qui manquait pour boucler « enregistrer → rappeler » sans toucher à l'ordinateur :
`record_scene` crée toujours une mémoire nouvelle, que plus aucun pad ne rappelle. Ici la
destination est fixée à l'avance, donc le pad qui la rappelle continue de la rappeler.
"""

from .. import entities as domain_entities, state as console_state

BLOCK = {
    "kind": "record_into_scene",
    "label": "Enregistrer dans une mémoire",
    "category": "Logique",
    "fields": [
        {
            "key": "scene_id",
            "label": "Mémoire",
            "type": "ref",
            "entity": "scene",
            "default": None,
            "hint": (
                "Écrase le contenu de cette mémoire avec les canaux touchés depuis le dernier "
                "enregistrement, et lui garde son nom. Le pad qui la rappelle n'a rien à changer."
            ),
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    entries = console_state.touched_entries()
    if not entries:
        ctx["record_into_scene_error"] = "Aucun canal touché depuis le dernier enregistrement"
        return "error"

    scene = domain_entities.overwrite_scene(pl.session, config.get("scene_id"), entries)
    if scene is None:
        ctx["record_into_scene_error"] = f"Mémoire {config.get('scene_id')} introuvable"
        return "error"

    # Mêmes marqueurs que `record_scene` : on remet "touché" à zéro, jamais les valeurs DMX.
    console_state.clear_touched()
    ctx["recorded_scene_id"] = scene.id
    return "success"
