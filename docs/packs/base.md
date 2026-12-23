# Pack `base` — Briques sans matériel

Logique (condition, delay, script, GO séquentiel, double appui ignoré, reprise douce d'un fader), appel HTTP, couleur et commande d'un widget, bascule d'état, changement de vue, déclenchement d'un autre widget, arrêt d'urgence.

Aucune installation ne retire ce pack : c'est aussi là qu'atterrit un bloc créé depuis l'éditeur intégré.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (16) | `condition`, `delay`, `http_call`, `ignore_double_press`, `next_step`, `panic`, `reset_step`, `route_by_trigger_source`, `script`, `set_color`, `set_color_led`, `soft_takeover`, `switch_view`, `toggle_state`, `trigger_widget`, `widget_command` |
| Widgets (18) | `checklist`, `chronometre`, `clavier`, `clock`, `color`, `conduite`, `conduite_go`, `knob`, `label`, `pad`, `pad_hold`, `panel`, `slider`, `slider_release`, `text`, `timer`, `web`, `xy` |

**Conduite** (`conduite`) : la liste des passages, qui suit les pads de sa vue. Chaque ligne désigne
un pad par son numéro dans la vue, donc elle reste juste quand la vue est dupliquée, restaurée ou
importée. Où en est le spectacle est gardé par le navigateur, un écran à la fois. Elle s'imprime
depuis sa fenêtre d'édition (`window.print` et CSS, sans bibliothèque PDF), jamais depuis le Player.
*Suivre une autre conduite* lui fait montrer les passages d'une conduite d'une autre vue, avec ou sans GO, et
suivre les pads de cette vue-là.

**Conduite avec GO** (`conduite_go`) : la même liste et la même fenêtre d'édition, avec un bouton GO qui
déclenche le pad du passage suivant, comme un clic. Un pad touché directement recale la liste. Un
second GO à moins d'une demi-seconde est ignoré. Si le serveur refuse le déclenchement, la liste
revient où elle était. GO se touche à l'écran seulement.

**Chronomètre de représentation** (`chronometre`) : depuis combien de temps le spectacle dure. Un seul par
projet, tenu par le serveur : toutes les vues du projet et tous les écrans montrent le même temps, relu
toutes les deux secondes et avancé entre-temps par l'horloge interne de l'écran, dont l'heure ne compte pas.
La remise à zéro demande d'arrêter, puis de garder le bouton appuyé deux secondes. L'état est gardé dans
`chronometres.json`, à côté de la base : il survit à un redémarrage, et ne suit pas l'export du projet.

**Clavier** (`clavier`) : lance les pads de sa vue avec les touches de l'ordinateur ou une
télécommande de présentation. Chaque ligne associe une touche, retenue par sa place sur le clavier, à
un pad désigné par son numéro dans la vue. Une touche vaut un clic : un déclenchement à l'appui, sans
`v`, rien au relâchement. Il n'écoute que dans le Player, quand la fenêtre est active.

**Pad (appui long)** (`pad_hold`) : ne déclenche son flow que si l'appui dure `seconds` (2 par défaut, bornée
de 0,5 à 10). L'appui se compte dans la page où il a lieu et rien n'est envoyé avant la fin : il n'y a pas de
relâchement à attendre du réseau. Une page figée ou cachée ne compte pas. À la fin, le widget demande
`/api/health` au serveur ; sans réponse en une seconde, rien ne part. Le déclenchement est ensuite celui d'un
clic, sans `v`. Seul le Player, au doigt, à la souris ou au clavier, demande l'appui long : une liaison MIDI,
une adresse OSC, `trigger_widget`, une séquence ou l'API lancent le flow tout de suite. Dans l'éditeur de vue,
le pad le rappelle s'il porte une liaison (`Binding`), pas pour une adresse OSC. Il n'apparaît pas dans les
listes de pads de `conduite`, `conduite_go` et `clavier`. Cas limites :
[guide](../user-guide.md#protéger-un-pad-dun-appui-involontaire).

**Ignorer un double appui** (`ignore_double_press`) : laisse passer un appui, puis ignore les suivants
pendant la durée réglée. L'état est propre au widget et repart à zéro au redémarrage du serveur. Deux
blocs de même durée dans le flow d'un même pad donnent la même réponse à un même appui. Un relâchement
(`v = 0`) suit son appui, et passe toujours si un appui passé attend encore le sien. Hors d'un widget,
par exemple posé sur une séquence, le bloc laisse tout passer.

**Reprise douce d'un fader** (`soft_takeover`) : retient un fader physique tant que la valeur à rejoindre
n'est pas sur le chemin qu'il vient de faire, à 2 % près. Cette valeur est la dernière passée par le widget,
gardée dans `pl.state` (`fader_value`, portée widget) et perdue au redémarrage ; un autre pack peut l'y
écrire. Le bloc ne regarde pas la vue affichée : il compare `ctx["previous_v"]`, la position d'avant le geste,
fournie par les packs `midi` et `osc`. Sans cette clé (écran, pad, séquence), tout passe. Quand il retient, il
écrit `ctx["shown_v"]`, et envoie au widget la commande `fader_held` avec la position du fader physique, que
*Fader*, *Fader (au relâchement)* et *Knob* dessinent ; une commande sans valeur l'efface. Cas limites :
[guide](../user-guide.md#éviter-quun-fader-fasse-sauter-la-lumière).

**Appel HTTP** (`http_call`) : appelle une adresse, avec un contenu JSON facultatif (`json_body`). Vide,
rien n'est joint. Mal écrit, rien ne part : sortie `error`, la ligne et la colonne dans
`ctx["http_error"]`. Un texte `"$nom"` prend la valeur de ce nom dans le contexte (`"$v"` : la valeur du
geste, 0 à 1), à n'importe quelle profondeur ; un nom inconnu part tel quel. Le contenu part avec
toutes les méthodes, GET compris. Un objet enregistré par l'API marche aussi, mais le champ l'affiche
`[object Object]` : tant qu'on n'y touche pas, il reste intact.

Tout est dans `packs/base/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/base/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
