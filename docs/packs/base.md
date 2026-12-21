# Pack `base` — Briques sans matériel

Logique (condition, delay, script, GO séquentiel), appel HTTP, couleur et commande d'un widget, bascule d'état, changement de vue, déclenchement d'un autre widget, arrêt d'urgence.

Aucune installation ne retire ce pack : c'est aussi là qu'atterrit un bloc créé depuis l'éditeur intégré.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (14) | `condition`, `delay`, `http_call`, `next_step`, `panic`, `reset_step`, `route_by_trigger_source`, `script`, `set_color`, `set_color_led`, `switch_view`, `toggle_state`, `trigger_widget`, `widget_command` |
| Widgets (12) | `checklist`, `clock`, `color`, `knob`, `label`, `pad`, `panel`, `slider`, `text`, `timer`, `web`, `xy` |

Tout est dans `packs/base/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/base/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
