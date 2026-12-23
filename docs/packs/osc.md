# Pack `osc` — OSC

Un `kind` de Device (`osc`), un bloc de sortie, et l'écoute OSC en entrée (déclencheurs de `kind` « osc »).

## Ce qu'il apporte

| | |
|---|---|
| Blocs | `osc_output` |
| Kinds de Device | `osc` |
| Déclenchement | `trigger/osc.svelte` — adresse OSC écoutée, portée par le nœud Déclencheur |
| Façade `pl` | `pl.osc.send` |

Un message reçu passe au flow `ctx["v"]`, `ctx["address"]`, `ctx["args"]` et `ctx["previous_v"]`, la valeur
précédente de cette adresse (`None` au premier message). La valeur s'affiche ensuite sur le widget, sauf si un bloc
a écrit `ctx["shown_v"]` : c'est alors celle-là, comme pour un fader MIDI.

Tout est dans `packs/osc/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/osc/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
