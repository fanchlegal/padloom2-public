# Pack `osc` — OSC

Un `kind` de Device (`osc`), un bloc de sortie, et l'écoute OSC en entrée (déclencheurs de `kind` « osc »).

## Ce qu'il apporte

| | |
|---|---|
| Blocs | `osc_output` |
| Kinds de Device | `osc` |
| Déclenchement | `trigger/osc.svelte` — adresse OSC écoutée, portée par le nœud Déclencheur |
| Façade `pl` | `pl.osc.send` |

Tout est dans `packs/osc/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/osc/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
