# Pack `base` — Briques sans matériel

Logique (condition, delay, script, GO séquentiel, double appui ignoré), appel HTTP, couleur et commande d'un widget, bascule d'état, changement de vue, déclenchement d'un autre widget, arrêt d'urgence.

Aucune installation ne retire ce pack : c'est aussi là qu'atterrit un bloc créé depuis l'éditeur intégré.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (15) | `condition`, `delay`, `http_call`, `ignore_double_press`, `next_step`, `panic`, `reset_step`, `route_by_trigger_source`, `script`, `set_color`, `set_color_led`, `switch_view`, `toggle_state`, `trigger_widget`, `widget_command` |
| Widgets (16) | `checklist`, `clavier`, `clock`, `color`, `conduite`, `conduite_go`, `knob`, `label`, `pad`, `panel`, `slider`, `slider_release`, `text`, `timer`, `web`, `xy` |

**Conduite** (`conduite`) : la liste des passages, qui suit les pads de sa vue. Chaque ligne désigne
un pad par son numéro dans la vue, donc elle reste juste quand la vue est dupliquée, restaurée ou
importée. Où en est le spectacle est gardé par le navigateur, un écran à la fois. Elle s'imprime
depuis sa fenêtre d'édition (`window.print` et CSS, sans bibliothèque PDF), jamais depuis le Player.

**Conduite avec GO** (`conduite_go`) : la même liste et la même fenêtre d'édition, avec un bouton GO qui
déclenche le pad du passage suivant, comme un clic. Un pad touché directement recale la liste. Un
second GO à moins d'une demi-seconde est ignoré. Si le serveur refuse le déclenchement, la liste
revient où elle était. GO se touche à l'écran seulement.

**Clavier** (`clavier`) : lance les pads de sa vue avec les touches de l'ordinateur ou une
télécommande de présentation. Chaque ligne associe une touche, retenue par sa place sur le clavier, à
un pad désigné par son numéro dans la vue. Une touche vaut un clic : un déclenchement à l'appui, sans
`v`, rien au relâchement. Il n'écoute que dans le Player, quand la fenêtre est active.

**Ignorer un double appui** (`ignore_double_press`) : laisse passer un appui, puis ignore les suivants
pendant la durée réglée. L'état est propre au widget et repart à zéro au redémarrage du serveur. Deux
blocs de même durée dans le flow d'un même pad donnent la même réponse à un même appui. Un relâchement
(`v = 0`) suit son appui, et passe toujours si un appui passé attend encore le sien. Hors d'un widget,
par exemple posé sur une séquence, le bloc laisse tout passer.

Tout est dans `packs/base/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/base/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
