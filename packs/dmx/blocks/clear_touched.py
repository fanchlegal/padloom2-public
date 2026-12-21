"""Repartir d'une feuille blanche avant un enregistrement, sans toucher à la lumière.

`record_scene` et `record_into_scene` n'enregistrent que les canaux marqués « touchés » depuis le
dernier enregistrement. Sans moyen d'effacer ces marqueurs, un réglage abandonné en cours de route
se retrouvait dans la mémoire suivante.
"""

from .. import state as console_state

BLOCK = {
    "kind": "clear_touched",
    "label": "Oublier les canaux touchés",
    "category": "Logique",
    "fields": [],
    "outputs": ["default"],
    # Pas de champ : il n'y a qu'un geste. Le nom dit ce qui se passe au monde (invariant 5) —
    # surtout pas « vider le programmeur », qui laisserait croire que la lumière s'éteint.
}


async def run(ctx, config, pl):
    # Les marqueurs seulement, jamais les valeurs DMX en sortie — même règle que `record_scene`
    # (cf. CAHIER_DES_CHARGES.md §6.6 devenu docs/packs/dmx.md).
    console_state.clear_touched()
    return "default"
