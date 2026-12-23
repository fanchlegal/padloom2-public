# API — padloom2

Mis à jour à chaque fois qu'une route est créée ou modifiée.

Base URL : `http://localhost:8000`
Auth : aucune en v1 (outil local/LAN de confiance, cf. `CAHIER_DES_CHARGES.md` §13)

Erreurs : une ressource introuvable renvoie `404 {"detail": "<Entité> <id> introuvable"}` (`backend/errors.py::NotFoundError`, géré globalement dans `main.py`). Une entrée refusée pour une autre raison (nom ambigu, device du mauvais type...) renvoie `400 {"detail": "<message>"}`, géré globalement pour toute erreur Python `ValueError` levée par une route ou un service.

---

## Projets

Une Vue réelle, un Device, une Fixture et une Scene appartiennent toujours à un Project (cf.
`CAHIER_DES_CHARGES.md` §4, `.dev/DECISIONS.md` DEC-26). Un modèle de vue (`is_template=true`)
n'appartient à aucun projet.

### GET /api/projects
**Réponse 200** : `[{ "id": 1, "name": "Défaut" }]`

### POST /api/projects
**Corps** : `{ "name": str }` · **Réponse 201** : le projet créé.

### GET /api/projects/{project_id}
**404** si inconnu.

### PATCH /api/projects/{project_id}
**Corps** : `{ "name"?: str }`.

### DELETE /api/projects/{project_id}
Supprime le projet et cascade sur ses Vues, Devices, Scenes et Séquences (les Fixtures suivent via la
cascade déjà existante Device → Fixture). **Réponse 204** — destructif, pas de confirmation
côté API (le frontend confirme avant d'appeler).

### GET /api/projects/{project_id}/export
Archive zip `<nom>.padloom2.zip` (DEC-69) : `project.json` (format `padloom2-project`, `format_version` 1 : périphériques, fixtures, scènes, séquences, vues avec leurs widgets et flows, liste des sons) + `audio/<chemin relatif>` pour chaque son, image ou vidéo de la bibliothèque utilisé par un bloc (champ `audio_file_select`, ou `ref` vers `files`), ou dont un script du projet écrit le nom en entier. Pas exportés : les modèles de vue et de projecteur (globaux), les blocs fournis avec l'application (fichiers suivis par git ; sans git, tous les blocs utilisés sont exportés ; en paquet installé, seuls les blocs du dossier `<dossier de données>/blocks/` sont exportés, y compris les copies personnalisées de blocs de pack), les sons désignés par un chemin absolu. Les **blocs perso** utilisés sont inclus (`blocks: [{kind, source}]` dans `project.json`). En-tête **`X-Export-Warnings`** : liste JSON (encodée pour l'URL) des fichiers non exportés (hors bibliothèque, introuvables) et de ceux qu'un script nomme, que l'import peut avoir à renommer. **404** si le projet n'existe pas.

### POST /api/projects/import
`multipart/form-data`, champ `file` = une archive exportée. Crée **toujours un nouveau projet** (nom suffixé « (import) », « (import 2) »… s'il est pris) : jamais d'écrasement. Tout ou rien. Tous les identifiants sont réécrits ; les références sont retrouvées par le `type` déclaratif des champs de bloc (comme la duplication de vue). Les sons sont copiés dans la bibliothèque : identique = réutilisé, contenu différent = nouveau nom `nom-<hash>.ext` (les références suivent). **201** : `{ "project_id", "name", "counts", "warnings", "ports", "blocks" }` ; `blocks` = les blocs perso apportés par l'archive : `{ kind, status: "missing"|"identical"|"different", source }` (`source` seulement pour `missing`) — **jamais installés par l'import** : l'appelant confirme puis appelle `POST /api/block-library` ;  `ports` = les périphériques dont le port MIDI/USB est introuvable ici, chacun avec `device_id`, `config` (actuelle), `config_key`, `missing`, `candidates` (ports disponibles) et `suggestion` (le plus proche) — à appliquer par `PATCH /api/devices/{id}` ; `warnings` = le reste à régler (bloc absent de la bibliothèque, script qui désigne un objet par son numéro ou qui écrit l'ancien nom d'un fichier importé sous un autre, son manquant, référence vide). **422** si le fichier n'est pas une archive valide, est d'une version plus récente, contient un nom de son dangereux, ou dépasse `MAX_IMPORT_MB` (défaut 2000).

---

## Vues

### GET /api/views?project_id={id}&is_template={bool}
Liste des vues (résumé, sans widgets). `widget_count` est calculé (`len(view.widgets)`), pas
stocké. `project_id` est requis mais **ignoré si `is_template=true`** : les modèles forment une
bibliothèque globale, tous projets confondus (cf. DEC-26). `is_template` par défaut `false`.

**Réponse 200**
```json
[{ "id": 1, "name": "Live Set 1", "description": null, "canvas_mode": "grid", "widget_count": 5, "project_id": 1, "is_template": false }]
```

### POST /api/views
**Corps** : `{ "name": str, "description"?: str, "canvas_mode"?: "grid"|"free", "canvas_config"?: {}, "project_id"?: int, "is_template"?: bool }`
Si `is_template=true`, `project_id` est forcé à `null` côté serveur quoi qu'il soit envoyé.
Sans `canvas_config`, la vue reçoit une grille de 8 colonnes sur 6 lignes : `{ "cols": 8, "rows": 6, "cell_size": 100, "gap": 12 }`.
**Réponse 201** : la vue créée (forme `ViewRead`, cf. GET /api/views/{id}).

### GET /api/views/{view_id}
Vue complète, widgets inclus.

**Réponse 200**
```json
{
  "id": 1, "name": "Live Set 1", "description": null,
  "canvas_mode": "grid", "canvas_config": {}, "project_id": 1, "is_template": false,
  "init_script": null,
  "widgets": [{ "id": 1, "view_id": 1, "kind": "pad", "layout": {}, "style": {} }]
}
```
**404** si la vue n'existe pas.

### PATCH /api/views/{view_id}
**Corps** : tout sous-ensemble de `{ "name", "description", "canvas_mode", "canvas_config", "init_script" }`.
- `init_script` (nullable) : code Python exécuté une fois côté serveur quand cette Vue passe de 0
  à 1 Player affiché — premier message `hello` (cf. §Live) reçu pour cette Vue alors qu'aucune
  autre connexion ne l'affichait déjà. Même bac à sable que le bloc `script` (`ctx`/`pl` exposés,
  `pl.dmx`/`pl.audio`/`pl.midi`/`pl.osc`/`pl.http`, `await` de haut niveau autorisé) —
  `backend/blocks/view_init.py`, réutilise `blocks/pl.py::Pl`. `ctx` contient `view_id`/`project_id`
  (pas de `widget_id`, ce script n'est rattaché à aucun widget). Une exception est journalisée
  (`_logger.warning`) mais n'empêche jamais la connexion WS du Player de s'établir. Un second Player
  qui ouvre la même Vue pendant qu'un premier l'affiche déjà ne redéclenche pas le script — il
  faut repasser par 0 (tous les Players sur cette Vue fermés) pour qu'il tourne à nouveau. Un Player qui
  revient d'une coupure (`again` dans son `hello`) ne le redéclenche pas, sauf si le serveur a redémarré.
**Réponse 200** : la vue mise à jour (forme `ViewRead`).

### Versions d'une vue (DEC-72)
- `GET /api/views/{view_id}/versions` → `[{ id, view_id, name, created_at, widget_count }]`, la plus récente d'abord.
- `POST /api/views/{view_id}/versions` `{ "name": str }` (1 à 120 caractères) → **201**, copie de la grille (`canvas_config`), du `init_script` et de chaque widget (kind, layout, style, déclencheurs, `local_no`, flow de blocs).
- `POST /api/views/{view_id}/versions/{version_id}/restore` → la vue restaurée (`ViewRead`). L'état d'avant est d'abord enregistré comme version « Avant restauration de « … » ». Les widgets encore présents gardent leur id, ceux supprimés depuis sont recréés (nouvel id, même `local_no`), ceux ajoutés depuis sont supprimés.
- `DELETE /api/views/{view_id}/versions/{version_id}` → **204**. **404** si la version n'appartient pas à cette vue. Les versions sont supprimées avec la vue.

### DELETE /api/views/{view_id}
Supprime la vue et cascade sur ses widgets (et leur `BlockFlow`).
**Réponse 204**.

### POST /api/views/{view_id}/duplicate
Duplique la vue (widgets + BlockFlows) dans un projet cible, en réécrivant par nom toute
référence à un Device/Fixture/Scene/Séquence/Vue trouvée dans un champ de bloc déclaré
`"type": "ref"` dont l'`entity` est `device`, `fixture`, `scene`, `sequence` ou `view`
(les kinds `audio_channel` et `widget` ne se remappent pas : leur valeur n'est pas un
identifiant de base) — sans correspondance dans le projet cible, le champ est vidé. Sert notamment à
"créer une vue depuis un modèle" (cf. DEC-26). Le `device_id` de chaque déclencheur est lui aussi remappé par
nom de Device (`kind=midi`) — `note`/`controller`/`channel`/`message` sont recopiés tels quels
(ce sont des constantes matérielles, cf. DEC-31) ; sans Device de même nom dans le projet cible,
`device_id` est vidé (warning) mais le reste de la liaison est conservé. `style.fixture_id`
(couleur écran ET retour LED depuis DEC-47) est remappé par nom comme toute référence Fixture.
Les déclencheurs (`Binding`) suivent le widget, avec leur `device_id` remappé par nom ; sans Device de même nom dans le projet cible, le déclencheur est copié `device_id` vidé et un avertissement est renvoyé (le geste est à ré-apprendre, le reste de la configuration est gardé).
La copie a toujours `is_template=false`, même si la source était un modèle.

**Corps** : `{ "name": str, "project_id": int }`
**Réponse 201** : `{ "view": ViewRead, "warnings": string[] }` — un warning par référence non
résolue dans le projet cible.

---

## Widgets

### GET /api/widgets?view_id={id}
Liste des widgets, filtrable par vue (`view_id` optionnel).

### POST /api/widgets
(Le corps accepte aussi `local_no` : pour recréer un widget supprimé à l'identique — le numéro n'est repris que s'il est libre dans la vue, sinon un nouveau est attribué. Ses déclencheurs se recréent à part, cf. §Déclencheurs externes.)
**Corps** : `{ "view_id": int, "kind": str, "layout"?: {}, "style"?: {} }`

`kind` est une **chaîne libre**, plus une énumération (R2) : le backend ne connaît aucune sorte de
widget. Les sortes disponibles sont les dossiers de `frontend/src/lib/widgets/` — aujourd'hui `pad`,
`slider`, `knob`, `xy`, `color`, `label`, `light`, `clock`, `timer`, `text`, `checklist`, `panel`,
`meter`, `audioplayer`, `seqmonitor`, `web`. Un `kind` inconnu du frontend est accepté en base et
s'affiche comme non supporté dans l'éditeur, plutôt que de faire échouer la requête.
`layout` (mode grille) : `{ "col": int, "row": int, "colspan"?: int, "rowspan"?: int }` — `colspan`/`rowspan` valent 1 si absents.
**Réponse 201** : le widget créé, avec un `local_no` assigné automatiquement (1er
widget de la vue = 1, jamais réassigné ensuite même si un widget est supprimé
entre-temps — cf. `pl.call_local` plus bas).
**404** si `view_id` ne correspond à aucune vue existante.

### GET /api/widgets/{widget_id}
**Réponse 200** : le widget. **404** si absent.

### PATCH /api/widgets/{widget_id}
**Corps** : tout sous-ensemble de `{ "kind", "layout", "style" }`. Les déclencheurs externes s'écrivent à part (`/api/bindings`), la table `binding` étant indépendante.
- `bindings` (lecture seule ici) : les déclencheurs externes du widget, renvoyés avec lui pour éviter un aller-retour de plus à l'affichage d'une vue. Ils s'écrivent via `/api/bindings` (cf. §Déclencheurs externes). Un widget peut en porter plusieurs, de `kind` différents — le champ unique `midi_binding` de la v1 a disparu en R3.
- `style.fixture_id` (int, optionnel, dans `style`) — un widget `light` seulement : couleur affichée à l'écran (Player), lue en direct depuis les canaux DMX de cette Fixture. Depuis DEC-76 (cf. `.dev/DECISIONS.md`), un `pad` n'a plus ce champ dans son inspecteur : il n'affiche plus de couleur de fixture à l'écran (poser un widget `light` à côté pour ça), et le retour LED physique qui s'appuyait dessus (`docs/packs/midi.md`/DEC-47, contrôleur MIDI type AKAI/Launchpad) n'est plus configurable pour un nouveau pad — reste actif seulement pour d'anciens widgets qui ont déjà cette valeur en base. Reconstruction prévue via un bloc dédié, cf. tâche `LED-FEEDBACK-PAD-01`.
- `feedback_source` : **supprimé** en R3 (mort depuis DEC-47). Un client qui l'envoie encore est silencieusement ignoré, comme tout champ inconnu. Utiliser `style.fixture_id`.

### DELETE /api/widgets/{widget_id}
Supprime le widget et son `BlockFlow` éventuel. **Réponse 204**.

---

## Blocs (BlockFlow d'un widget)

Catalogue de blocs (Phase 2 + 2bis + migration DEC-15 à DEC-21). `trigger` est le seul bloc encore réellement natif (point d'entrée du flow, pas un bloc avec un `run()`) — tous les autres sont des blocs bibliothèque (fichiers Python sous `backend/blocks/library/`, cf. section dédiée plus bas) : `condition`, `delay`, `script`, `select_fixture`, `switch_view`, `record_scene`, `recall_scene`, `set_color`, `toggle_state`, `route_by_trigger_source`, `http_call`, `osc_output`, `midi_output`, `dmx_channels`, `dmx_roles`, `audio_output`, `audio_play_chosen`, `audio_stop`, `audio_toggle`, `audio_bank_play`, `audio_seek`, `audio_set_volume`, `audio_preload`, `panic`, `play_sequence`, `stop_sequence`, `pause_sequence`, `resume_sequence`, `next_step`, `reset_step`, `effect_fixtures`, `effect_channels`, `effect_stop`, `blind_enter`, `blind_apply`, `blind_discard`, `highlight`, `submaster`,
`audio_loop_mark_start`, `audio_loop_mark_end`, `audio_loop_clear`. Même contrat externe pour tous (paramètres `data`, sorties) qu'avant leur migration — décrits ci-dessous.

`ctx["trigger_source"]` : présent sur tout déclenchement réel (jamais falsifiable depuis un `context` envoyé par l'appelant, cf. `POST /api/widgets/{id}/trigger` ci-dessous — écrasé côté serveur après le spread). Vaut `"http"` pour un appel HTTP (clic Player, panneau "Tester", appel API direct — même mécanisme dans les trois cas), `"midi"` pour un appui physique sur un contrôle MIDI lié (un `Binding` de kind `midi`), ou `"midi_release"` quand on relâche un bouton lié par un `Binding` de kind `midi_release` (flash maintenu, cf. `docs/packs/midi.md`) — dans ce dernier cas `ctx["v"]` vaut toujours 0, et `route_by_trigger_source` le fait sortir par `autre`. `route_by_trigger_source` (aucun champ, sorties `http`/`midi`/`osc`/`schedule`/`autre`) lit ce champ pour brancher un flow différemment selon l'origine — `autre` couvre toute origine pas encore posée (ex. une future entrée OSC/DMX, cf. `.dev/TASKS.md` INPUTS-01).

### GET /api/widgets/{widget_id}/block-flow
Renvoie le `BlockFlow` du widget — créé vide (`{"nodes": [], "edges": []}`) au premier accès si aucun n'existe encore.
**404** si le widget n'existe pas.

### PUT /api/widgets/{widget_id}/block-flow
**Corps** : `{ "graph_data": { "nodes": [...], "edges": [...] } }` — remplace le graphe entier (pas de patch partiel, comme une sauvegarde de canvas classique).

**Format d'un nœud** : `{ "id": str, "type": str, "data"?: {} }` (`type` un des blocs listés ci-dessus).
**Format d'une edge** : `{ "id": str, "source": node_id, "target": node_id, "sourceHandle"?: str }` — `sourceHandle` sélectionne quelle sortie du nœud source déclenche cette edge (`null` = sortie unique par défaut) ; plusieurs edges partant du même `(source, sourceHandle)` s'exécutent en parallèle, pas en séquence.

Paramètres par type de bloc (`data`) :
- `condition` : `{ "expression": str }` — expression Python évaluée avec les clés du contexte comme variables (ex. `"v > 0.5"`). Sorties : `true` / `false`.
- `delay` : `{ "seconds": float }`. Sortie : `default`, après le délai (horloge monotone, pas de dérive). Coupé par `panic` : la sortie n'est alors jamais émise.
- `script` : `{ "code": str }` — code Python de confiance (pas de sandbox), reçoit `ctx` (dict, mutable) **et `pl`** (façade `pl.audio`/`pl.dmx`/`pl.midi`/`pl.osc`/`pl.http`, cf. section "Blocs bibliothèque" plus bas — `await pl.dmx.send(...)` fonctionne directement dans le script, pas seulement muter `ctx`, cf. `.dev/DECISIONS.md` DEC-21). Sortie : `default`.
- `http_call` : `{ "method": str, "url": str, "json_body"?: str | {} | [] }`. `json_body` : du texte JSON (ce que saisit l'éditeur, à préférer : il n'affiche pas un objet) ou directement l'objet ; absent, `null` ou texte vide = aucun corps. Un texte `"$clé"` prend `ctx["clé"]` si elle existe, sinon part tel quel. Sorties : `success` / `error` (statut et corps dans `ctx["http_status"]`/`ctx["http_body"]`, ou `ctx["http_error"]` si le réseau échoue ou si le JSON est mal écrit, auquel cas rien n'est envoyé).
- `dmx_output` : deux modes selon `target` (valeurs stockées `"device"` / `"selection"` ; l'interface les affiche « Canaux directs » / « Projecteurs (par rôle) » via `option_labels` des métadonnées du bloc, cf. DEC-63) :
  - `target: "device"` (ou absent, par défaut) : `{ "device_id": int, "channels": [{ "channel": int, "source": "fixed"|"v"|"x"|"y", "value"?: int }] }` — `device_id` référence un `Device` de kind `dmx_artnet` ou `dmx_usb`.
  - `target: "selection"` (« Projecteurs (par rôle) », mode console, cf. `docs/packs/dmx.md`) : `{ "target": "selection", "fixture_ids"?: [int], "roles": [{ "role"?: str, "source"?: "fixed"|"v"|"x"|"y", "value"?: int }] }` — pour chaque `Fixture` de `fixture_ids` (vide = les Fixtures actuellement sélectionnées, cf. `select_fixture`) et chaque entrée de `roles`, résout le canal du rôle chez cette Fixture (ignore celles qui n'ont pas ce rôle) et y écrit la valeur ; marque ces canaux « touchés » dans le Programmeur. `error` (`ctx["dmx_error"]`) si aucun rôle, aucun projecteur, ou aucun projecteur qui ait un des rôles. Ancien format `{ "role", "source", "value" }` (un seul rôle) toujours lu. Les rôles se saisissent en JSON (le champ `role_values`, un éditeur de lignes dédié à ce seul bloc, a été retiré en R1 — contraire à l'invariant 4).
  - `source: "fixed"` utilise `value` (0-255) tel quel ; les autres lisent le contexte et le normalisent 0..1 → 0..255. Sorties : `success` / `error` (`ctx["dmx_error"]`).
  - `fade` (nombre, secondes, défaut 0, les deux modes) : interpole depuis la valeur courante du buffer DMX jusqu'à la cible (~20 Hz). `success` n'est émis qu'à la fin du fondu ; les devices d'un même envoi fondent en parallèle. Un nouvel envoi sur un canal (avec ou sans fondu) interrompt le fondu en cours sur ce canal.
- `midi_output` : `{ "device_id": int, "message": "note_on"|"note_off"|"control_change"|"program_change", "channel": int, "note"?: int, "velocity"?: int|"$v", "controller"?: int, "value"?: int|"$v" }` — `device_id` référence un `Device` de kind `midi` (`config.port_name`). `velocity`/`value` acceptent `"$v"`/`"$x"`/`"$y"` (normalisé 0..1 → 0..127). Sorties : `success` / `error` (`ctx["midi_error"]`). **Non validé avec un vrai port MIDI dans cet environnement de dev** — cf. `.dev/DECISIONS.md` DEC-08.
- `audio_output` : `{ "file": str, "channel"?: str, "mode"?: "exclusive"|"layer", "start_at"?: float, "volume"?: number }` — pas de `Device` associé (lecture locale). `volume` (0-100, défaut 100) : volume de départ de cette lecture, changeable en direct par la suite avec `audio_set_volume`. `file` : chemin absolu, ou chemin relatif résolu depuis `AUDIO_FILES_DIR` (cf. §Audio plus bas — c'est ce que renvoie le browser de fichiers). `channel` est un groupe **logique** (pas une sortie matérielle) ; en mode `exclusive` (défaut), démarrer une lecture coupe celle en cours sur le même canal **et annule les blocs `delay` encore en attente sur la branche `on_start` de la lecture précédente** (ex. une cue lumière programmée à 12s qui ne doit pas partir après que le son a été coupé, cf. `.dev/DECISIONS.md` DEC-05/DEC-09). La sortie matérielle (quelle carte son) est un réglage global, pas un champ de ce bloc — cf. `PUT /api/audio/output-device`. Sorties : `on_start` (déclenchée immédiatement, pendant que le son continue de jouer — permet de chaîner des `delay` pour synchroniser des cues), `on_end` (à la fin de la lecture), `error` (`ctx["audio_error"]`, si le fichier est manquant ou illisible). `start_at` (secondes, défaut 0) démarre directement à cette position plutôt qu'au début du fichier. **Lecture réelle non déclenchée automatiquement par les tests** (produirait un son audible) — cf. `.dev/DECISIONS.md` DEC-08.
- `audio_fade_in` : `{ "file": str, "channel"?: str, "fade"?: number, "start_at"?: float, "volume"?: number }` (`fade` en secondes, défaut 3 ; 0 = départ net) — monte du silence à `volume` et coupe net la lecture en cours sur le canal. Mêmes sorties que `audio_output`. Équivalent script : `await pl.audio.fade_in(file, seconds, ...)`.
- `audio_crossfade` : mêmes champs et mêmes sorties — la lecture en cours sur le canal descend pendant que la nouvelle monte, puis s'arrête sans émettre `on_end` (elle a été remplacée) ; ses cues en attente sont annulées dès le début du fondu. Le canal passe à la nouvelle lecture quand elle est prête à sortir : un fichier illisible (`error`) laisse jouer celle en cours. `audio_stop` et `panic` coupent les deux. Équivalent script : `await pl.audio.crossfade(file, seconds, ...)`.
- `audio_play_chosen` : `{ "file"?: str, "channel"?: str, "volume"?: number }` — joue `ctx["file"]` (envoyé par le widget `soundlist`), sinon `file`, et coupe net la lecture en cours sur le canal. Mêmes sorties que `audio_output` ; `error` (`ctx["audio_error"]`) si aucun des deux n'est donné.
- `audio_excerpt` : `{ "file": str, "channel"?: str, "start_at"?: float, "end_at"?: float | null, "plays"?: int, "volume"?: number, "fade"?: float }` — joue le passage de `start_at` à `end_at` (secondes dans le fichier ; `end_at` absent, `null` ou au-delà du fichier = sa fin) `plays` fois de suite (défaut 1, `0` = sans fin), et coupe net la lecture en cours sur le canal. `fade` : la première lecture monte du silence à `volume` sur cette durée, en secondes. Mêmes sorties que `audio_output` ; `on_end` une seule fois, après la dernière lecture. `error` (`ctx["audio_error"]`), sans couper la lecture en cours : fichier illisible, début après la fin du fichier, fin avant le début, passage de moins de 0,05 s, `plays` négatif ou non entier. `audio_seek` reste dans le passage. Équivalent script : `await pl.audio.play_excerpt(file, start, end, plays, ...)`.
- `audio_stop` : `{ "channel"?: str, "fade"?: number }` (défaut `"principal"`, `fade` en secondes, défaut 0) — coupe la lecture en cours sur ce canal et annule les blocs `delay` encore en attente sur ses branches (`on_start` d'un `audio_output` précédent), même mécanisme que le remplacement par une nouvelle lecture exclusive mais déclenché explicitement. Exception : un arrêt placé lui-même sur la branche `on_start` ou `on_end` du son laisse cette branche se terminer. Sortie : `default`. Idempotent (aucune erreur si le canal est déjà inactif). Avec `fade` > 0 : le volume du canal descend linéairement à 0 sur cette durée (~20 Hz) puis la lecture est arrêtée ; `default` n'est émis qu'à la fin, et les cues rattachées au canal continuent de se déclencher pendant le fondu (elles ne sont annulées qu'à l'arrêt final). Un son lancé sur le canal pendant le fondu n'est pas touché ; `panic` coupe le flow. Équivalent script : `await pl.audio.fade_out(channel, seconds)`.
- `audio_preload` : `{ "file": str }` — décode le fichier en mémoire pour que la prochaine lecture démarre sans délai (un mp3/flac de plusieurs minutes met du temps à décoder). Sorties : `default` / `error` (`ctx["audio_error"]`). Le cache (float32, `AUDIO_CACHE_MB`, défaut 1024, le plus ancien évincé au-delà) est aussi rempli par toute lecture, et invalidé si le fichier change. Utilisable depuis `View.init_script` : `await pl.audio.preload("cues/boom.mp3")` charge les sons à l'ouverture de la Vue.
- `play_sequence` : `{ "sequence_id": int, "loop"?: bool }` — lance une séquence (cf. §Séquences) et rend la main immédiatement, la séquence continue en arrière-plan. `stop_sequence`, `pause_sequence`, `resume_sequence` : `{ "sequence_id": int }`, mêmes verbes séparés. Sorties (les quatre) : `default` / `error` (`ctx["sequence_error"]`, ex. séquence introuvable).
- `blind_enter` : aucun champ, active le mode aveugle (DEC-68) — sortie `blind`. Tant qu'il est actif, `dmx_roles`, `dmx_role_index`, `recall_scene` et `recall_scene_up_down` ne modifient que le Programmeur (`console_state`), pas la sortie DMX. `blind_apply` : `{ "fade"?: s }`, envoie les valeurs préparées, tous les devices en même temps, et sort ; un device repris en plein fondu n'arrête pas les autres, tous repris le flow s'arrête là. `blind_discard` : aucun champ, restaure le Programmeur d'avant et sort. Les deux dernières sortent par `live` (aussi si le mode n'était pas actif). État en mémoire (remis à zéro au redémarrage).
- `highlight` : `{ "action"?: "on"|"off" }` — `on` met les projecteurs sélectionnés à 255 sur leurs rôles `dimmer`/`red`/`green`/`blue`/`white` (effet `hold` nommé `highlight`, sans toucher au Programmeur) ; `off` rend les valeurs d'avant. Sorties `success` / `error` (`ctx["highlight_error"]` : aucune sélection). Un autre envoi DMX sur un de ses canaux lui en prend la main.
- `submaster` : `{ "scene_id"?: int, "source"?: "v"|"fixed", "level"?: 0-100 }` — règle le niveau (0..1) d'une scène fixe (`ctx["v"]` d'un fader, ou `level` %) et envoie ses canaux. Canaux d'intensité (`dimmer`, `red`, `green`, `blue`, `white`, `amber`, `uv`, `warm`, `cold`, ou sans fixture) : valeur × niveau, **HTP** entre les submasters (le plus haut gagne). Autres rôles : valeur brute tant que le niveau > 0, non remis à 0 à 0 %. Niveaux en mémoire, remis à zéro par `panic`. Sorties `success` / `error` (`ctx["submaster_error"]`, ex. scène introuvable).
- `effect` : `{ "name"?: str, "shape"?: "sine"|"triangle"|"square"|"chase"|"random", "target"?: "fixtures"|"device", "fixture_ids"?: [int], "role"?: str, "device_id"?: int, "channels"?: str, "lo"?: 0-255, "hi"?: 0-255, "period"?: s, "spread"?: %, "width"?: int, "duration"?: s, "at_end"?: "restore"|"keep" }` — effet lumière en tâche de fond à 20 Hz (DEC-67), rend la main aussitôt. Cible : le `role` (défaut `dimmer`) des `fixture_ids` (dans l'ordre), ou des `channels` (`"1, 3-5"`) d'un device DMX. `period` = durée d'un cycle (chenillard : d'un tour), `spread` décale les projecteurs dans le cycle (100 = répartis sur tout le cycle), `width` = projecteurs allumés du chenillard. `duration` 0 = jusqu'à `effect_stop` ; **dans une séquence, 0 = la durée du bloc**. Relancer le même `name` remplace l'effet (après restitution de ses valeurs d'avant). Tout autre envoi DMX sur un de ses canaux lui en prend la main (comme pour un fondu) ; un effet sans canal s'arrête seul. À la fin il rend la valeur d'avant (`at_end: "restore"`, défaut) ou garde la dernière (`keep`). Sorties : `success` / `error` (`ctx["effect_error"]`, ex. aucun projecteur, canaux illisibles, device non DMX).
- `effect_stop` : `{ "name"?: str, "at_end"?: "restore"|"keep" }` — arrête l'effet de ce nom (vide = tous). Sortie : `default`. Scripts : `await pl.effects.start(name, [(device_id, canal), ...], shape=..., ...)`, `await pl.effects.stop(name)`.
- `panic` : aucun champ. Coupe tout : les séquences, les effets lumière (sans rendre leurs valeurs d'avant), lectures audio (et cues rattachées à leur canal), blocs `delay` en attente, fondus DMX en cours, puis met à 0 les 512 canaux de **tous** les devices DMX (Art-Net et USB). Sortie : `default`. Global au process (l'audio et les flows ne sont pas scopés par projet). Pas interrompus : un bloc `script` en plein `asyncio.sleep`, un `http_call` en vol. Équivalent script : `await pl.panic()`.
- `audio_toggle` : `{ "file": str, "channel"?: str, "start_at"?: float, "volume"?: number }` (mode toujours `exclusive`, `volume` : idem `audio_output`, ne s'applique qu'au premier démarrage) — un seul pad pour lecture/pause/reprise : si le canal est en train de jouer, met en pause (sortie `paused`) ; s'il est en pause, reprend (sortie `resumed`) ; sinon démarre une lecture comme `audio_output` (sorties `on_start`/`on_end`/`error`, `start_at` ne s'applique qu'à ce démarrage). Pause = silence sans perdre la position (le flux audio reste ouvert), pas un arrêt — contrairement à `audio_stop`. `pl.audio.status(channel)` (`"stopped"`/`"playing"`/`"paused"`) est ce que ce bloc interroge ; disponible aussi à un bloc `script` personnalisé. **Lecture réelle non déclenchée automatiquement par les tests** (idem `audio_output`) — vérifié en conditions réelles (vrai fichier mp3, vraie sortie audio) le 14/09/2026.
- `audio_bank_play` (AUDIO-BANK-01/DEC-73) : `{ "file": str, "channel"?: str, "volume"?: number }` (mode toujours `exclusive`, toujours depuis 0 — pas de `start_at`) — banque de chansons : plusieurs pads, un fichier chacun, partageant le même `channel`. Distingue CE pad d'un AUTRE via `widget_id` (`ctx["widget_id"]`), contrairement à `audio_toggle` qui ne regarde que l'état du canal : si le canal joue déjà le fichier lancé par CE widget, met en pause (`paused`) puis reprend (`resumed`) au appuis suivants ; si le canal joue le fichier d'un AUTRE widget (ou est arrêté), démarre ce fichier comme `audio_output` (coupe l'ancien, `on_start`/`on_end`/`error`). `pl.audio.current_widget(channel)` est ce que ce bloc interroge en plus de `status(channel)`. Couleur du pad côté frontend (rouge en lecture, orange en pause) calculée depuis `audioProgress[widget.id]` (le bloc diffuse toujours son propre `widget_id` en jouant), pas de nouveau canal de diffusion — cf. `audio_progress` plus bas. **Lecture réelle non déclenchée automatiquement par les tests** (idem `audio_output`).
- `audio_seek` : `{ "channel"?: str, "seconds": float }` — repositionne une lecture déjà en cours sur ce canal (même primitive que `POST /api/audio/seek`, cf. §Audio, utilisé par le scrub de l'AudioPlayer). Sans effet si le canal n'a rien en cours. Sortie : `default`.
- `audio_set_volume` : `{ "channel"?: str, "source"?: "fixed"|"v", "volume"?: number, "fade"?: number }` — change le volume d'une lecture déjà en cours sur ce canal, appelable depuis n'importe quel pad (pas seulement celui qui a lancé la lecture). `source: "fixed"` (défaut) : `volume` (0-100) fixe. `source: "v"` : lit `ctx["v"]` (0..1, valeur d'un widget continu — ex. Slider — comme le mode "sélection" de `dmx_output`), pour piloter le volume en direct depuis un fader plutôt que de le fixer une fois pour toutes ; absent/hors bornes → clampé à 0..1. Sans effet si le canal n'a rien en cours. `fade` (secondes, défaut 0) : le volume glisse de sa valeur courante à la cible (~20 Hz) au lieu de sauter ; `default` n'est émis qu'à la fin. Un autre réglage de volume sur le canal (fondu ou non, ex. un fader) reprend la main et coupe le flow du fondu ; `panic` aussi ; un son terminé ou remplacé pendant le fondu n'est pas touché. Équivalent script : `await pl.audio.fade_volume(channel, 0.3, seconds)`.
- `audio_speed` : `{ "channel"?: str, "range"?: number }` — vitesse de la lecture en cours sur ce canal, selon `ctx["v"]` : 0.5 = normale, 1 = plus vite de `range` % (défaut 8, 50 au plus), 0 = plus lent d'autant. La hauteur suit. Sans effet si le canal n'a rien en cours ; une nouvelle lecture repart à la vitesse normale. Sortie : `default`. Équivalent script : `pl.audio.set_speed(channel, 1.05)`.
- `audio_loop_mark_start` : `{ "channel"?: str }` — looper "à la Ableton" (cf. `.dev/DECISIONS.md` DEC-45) : capture la position actuelle de ce canal comme début de boucle. Efface une éventuelle fin déjà marquée (désactive une boucle en cours). Sortie : `default`.
- `audio_loop_mark_end` : `{ "channel"?: str }` — capture la position actuelle comme fin de boucle et **active** le bouclage, seulement si un début a déjà été marqué et lui est antérieur. Sorties : `activated` / `ignored` (rien marqué avant, ou fin ≤ début). Une fois active, la lecture revient à `loop_start` sample-accurate dès qu'elle atteint `loop_end` — dans le callback audio lui-même, jamais par un seek périodique (pas de décrochage audible à chaque tour).
- `audio_loop_clear` : `{ "channel"?: str }` — désactive la boucle ; la lecture continue normalement au-delà de l'ancienne fin de boucle. Sortie : `default`.
- `osc_output` : `{ "device_id": int, "address": str, "args": [...] }` — `device_id` référence un `Device` de kind `osc`. Un argument de la forme `"$v"` est résolu depuis le contexte au déclenchement. Sorties : `success` / `error` (`ctx["osc_error"]`).
- `select_fixture` (mode console) : `{ "fixture_ids": [int], "mode": "replace"|"add"|"toggle" }` — met à jour la Sélection courante (état runtime, non persisté). Sortie : `default`. `ctx["selected_fixture_ids"]` contient la sélection résultante.
- `switch_view` (mode console) : `{ "target_view_id": int }` — diffuse `{"type": "view_changed", "view_id": int}` sur `/ws` pour que le Player affiche effectivement la nouvelle vue (cf. §Live). C'est cette navigation (reconnexion WS + nouveau `hello`) qui met à jour quelle Vue est active pour la résolution des liaisons MIDI physiques — pas d'état contrôleur→vue séparé à maintenir. Sorties : `success` / `error` (`ctx["switch_view_error"]`).
- `record_scene` (mode console) : `{ "name"?: str }` — crée une `Scene` à partir des canaux marqués "touchés" dans le Programmeur (erreur si aucun), puis réinitialise le marquage. Sorties : `success` / `error` (`ctx["record_scene_error"]`). `ctx["recorded_scene_id"]` sur succès.
- `record_into_scene` (mode console) : `{ "scene_id": int }` — remplace les `entries` de cette `Scene` par les canaux touchés, puis réinitialise le marquage. Sorties : `success` / `error` (`ctx["record_into_scene_error"]`). `ctx["recorded_scene_id"]` sur succès.
- `correct_scene` (mode console) : `{ "scene_id": int }` — ne change dans les `entries` de cette `Scene` que les canaux retouchés dont la valeur est encore en place, garde les autres, puis réinitialise le marquage. Sorties : `success` / `error` (`ctx["correct_scene_error"]` : rien de retouché, scène introuvable). `ctx["recorded_scene_id"]` sur succès.
- `recall_scene` (mode console) : `{ "scene_id": int }` — envoie les `entries` d'une `Scene` existante (regroupées par device). `fade` (secondes, défaut 0) : fondu depuis l'état courant vers la scène, mêmes règles que `dmx_output`. Sorties : `success` / `error` (`ctx["recall_scene_error"]`).
- `recall_scene_up_down` (mode console) : `{ "scene_id": int, "fade_up"?: s, "fade_down"?: s }` (défauts 0) — comme `recall_scene`, avec un temps pour les canaux dont la valeur monte et un pour ceux dont elle descend, par rapport à la valeur demandée au déclenchement. `success` au bout du plus long des deux. Sorties : `success` / `error` (`ctx["recall_scene_error"]`).
- `set_color` : `{ "color": str }` (hex, ex. `"#ef4444"`) — diffuse `{"type": "widget_color", "widget_id": int, "color": str}` sur `/ws` (cf. §Live) pour le widget qui a déclenché ce flow (`ctx["widget_id"]`, cf. plus bas). Aucune écriture en base : purement une diffusion en direct, le widget reprend sa couleur configurée (`style.color`) au prochain chargement de page. Ne fait rien si `ctx["widget_id"]` ou `color` est absent. Sortie : `default`.
- `next_step` : `{ "name"?: str, "count"?: int, "loop"?: "loop"|"stay" }` (défauts `"go"`, 4, `"loop"`) — GO séquentiel : chaque exécution avance un compteur (`runtime_state.next_step`, non persisté, partagé par tous les widgets qui utilisent le même `name`) et sort par la sortie `1`…`count` (max 8). Après la dernière : repart à `1` (`loop`) ou reste dessus (`stay`). Sorties : `1` à `8`. `reset_step` : `{ "name"?: str }`, remet ce compteur à zéro. Sortie : `default`.
- `ignore_double_press` : `{ "seconds"?: float }` (défaut 1) — laisse passer un déclenchement, puis ignore ceux du même widget pendant `seconds` (état runtime, non persisté). Un relâchement (`v` = 0) suit le sort de son appui. Sans `ctx["widget_id"]`, tout passe. Sorties : `passed` / `ignored`.
- `soft_takeover` : aucun champ — laisse passer un geste si la dernière valeur passée par ce widget (`pl.state`, clé `fader_value`, portée widget) est entre `ctx["previous_v"]` et `ctx["v"]`, à 0,02 près ; sinon le retient, écrit `ctx["shown_v"]` et envoie au widget la commande `fader_held` (`{"v": float|null}`, `null` quand le fader a repris la main). Sans `previous_v`, sans valeur connue ou sans `ctx["widget_id"]`, tout passe. Sorties : `passed` / `held`.
- `toggle_state` : `{ "key"?: str }` (défaut `"on"`) — inverse un état on/off runtime propre à ce widget (`console_state.toggle_widget_state(widget_id, key)`, non persisté, cf. `.dev/DECISIONS.md` DEC-06/DEC-12), et sort par la branche correspondant au nouvel état. Sorties : `on` / `off`. Combiné avec `set_color` sur chaque branche, permet de composer un pad "switch"/"toggle" sans notion de mode de pad dédiée. Ne fait rien (sort par `off`) si `ctx["widget_id"]` est absent.

### POST /api/widgets/{widget_id}/trigger
Exécute le `BlockFlow` du widget immédiatement, in-process (cf. `.dev/DECISIONS.md` DEC-04).
**Corps** : `{ "context"?: {}, "wait"?: bool }` — contexte initial (ex. `{"v": 1.0}` pour un fader). `widget_id`/`view_id`/`project_id`/`trigger_source` (toujours `"http"` sur ce endpoint ; `"midi"` pour un contrôle physique, `"osc"` pour un message OSC) y sont injectés automatiquement par le serveur (utilisable par les blocs, ex. `set_color`/`toggle_state`/`route_by_trigger_source` ci-dessus) — inutile de les passer soi-même, une valeur fournie dans `context` serait de toute façon écrasée. Même injection pour un déclenchement physique MIDI (`midi_dispatch.py`), avec `trigger_source: "midi"`.
`wait` (défaut `true`) : attendre la fin du flow, donc la fin du son qu'il joue, et rendre son journal. À `false`, la réponse est un **204** vide dès que le flow est lancé : c'est ce qu'envoie le Player, car un navigateur ne garde que six requêtes ouvertes à la fois.
**Réponse 200**
```json
{
  "steps": [{ "node_id": "c1", "type": "condition", "handle": "true", "error": null }],
  "context": { "v": 1.0, "message": "..." }
}
```
`steps` est le journal d'exécution dans l'ordre de complétion (c'est ce qu'affiche le panneau *Tester*). Une erreur dans un bloc (type inconnu, exception) apparaît dans `error` sans interrompre le reste du flow.
Diffuse aussi `{"type": "widget_triggered", "widget_id": int}` à tous les clients `/ws` connectés (cf. §Live plus bas), juste avant d'exécuter le flow — même chose pour un appui MIDI ou OSC. Si `context` contient `v` (un fader ou un knob bougé à l'écran), diffuse ensuite `{"type": "widget_value", "widget_id": int, "v": …}`, toujours avant le flow.
**404** si le widget n'existe pas.

---

## Audio

### GET /api/audio/waveform?file={relatif|absolu}&bars={80}
Amplitude max par tranche, normalisée 0-1 sur `bars` colonnes — pour l'aperçu waveform du widget
AudioPlayer (`WidgetType.audioplayer`, `style.file`). Repris de padloom v1.
**Réponse 200** : `{ "bars": [float, ...] }` (longueur = `bars`)
**404** si le fichier n'existe pas. **422** si le fichier existe mais n'est pas un audio lisible.

### GET /api/audio/metadata?file={relatif|absolu}
Tags (titre/artiste/album) + infos techniques (durée/samplerate/canaux) d'un fichier audio —
best-effort (soundfile pour la technique, mutagen pour les tags ; une lib qui échoue sur un format
ne fait jamais planter l'autre). Pour le widget AudioPlayer.
**Réponse 200** : `{ "filename": str, "duration"?: float, "samplerate"?: int, "channels"?: int, "title"?: str | null, "artist"?: str | null, "album"?: str | null }`
**404** si le fichier n'existe pas.

### POST /api/audio/seek
Repositionne une lecture déjà en cours sur un canal — pour le scrub (clic/glisser) sur la forme
d'onde ou la barre de progression du widget AudioPlayer. N'a d'effet que si ce canal joue
réellement quelque chose (`outputs/audio.py::seek`) ; sans effet (200, pas d'erreur) sur un canal
inactif — cliquer après la fin d'une lecture reste un geste normal, pas une erreur à afficher.
**Corps** : `{ "channel": str, "seconds": float }` — `seconds` est clampé dans `[0, durée du
fichier]`. Pas une action de flow (aucun `BlockFlow`/bloc associé) : AudioPlayer reste un widget
passif (cf. `.dev/DECISIONS.md` DEC-39) qui contrôle juste le transport de ce qui joue déjà, sur le
canal qu'il surveille (`progress.channel`, reçu via `audio_progress` sur `/ws`).
**Réponse 200** : `{ "status": "ok" }`

### GET /api/audio/output-devices
Détection réelle des sorties audio matérielles disponibles (`sounddevice.query_devices()`).
**Réponse 200** : `[{ "index": int, "name": str, "is_default": bool }, ...]`

### GET /api/audio/output-device
La sortie choisie, gardée d'un démarrage à l'autre par le nom de l'appareil (son `index` peut changer).
**Réponse 200** : `{ "device": int | null, "missing": str | null }`. `device` : son numéro en ce moment, `null` = la sortie par défaut du système. `missing` : le nom de la sortie choisie si elle n'est pas là ; le son sort alors par celle par défaut.

### PUT /api/audio/output-device
**Corps** : `{ "device": int | null }`, un `index` de `GET /api/audio/output-devices`.
Change la sortie matérielle de **toutes** les lectures, à partir de la suivante. **200** : la même réponse que `GET`. **400** si ce numéro n'existe pas. **507** si le choix n'a pas pu être enregistré : il vaut jusqu'au redémarrage.

### GET /api/audio/levels?project_id={id}
Le niveau perçu des sons d'un projet (ceux que ses blocs jouent et que ses scripts nomment en entier). Répond tout de
suite : un son pas encore mesuré est rendu `pending` et mesuré en arrière-plan, la page redemande.
**Réponse 200** : `{ "target": float, "sounds": [{ "file": str, "state": str, "sound": str | null, "lufs": float | null, "proposal": float, "gain": float | null, "here": bool }, ...] }`
- `state` : `measured`, `pending`, `silent`, `missing`, `unreadable`, ou `unused` (corrigé, mais plus utilisé par le projet)
- `sound` : l'empreinte du contenu, à repasser à `remove`
- `proposal` : la correction proposée en dB, 0 = rien à proposer ; `gain` : celle acceptée, `null` s'il n'y en a pas
- `here` : la correction appartient à ce projet (sinon à un autre, et elle s'applique quand même)

**404** si le projet n'existe pas.

### POST /api/audio/levels/accept
**Corps** : `{ "project_id": int, "files": [str, ...] }`. Garde la correction proposée pour ces fichiers ; un fichier
pas encore mesuré, ou sans proposition, est ignoré. **200** : la même réponse que `GET`.

### POST /api/audio/levels/remove
**Corps** : `{ "project_id": int, "sounds": [str, ...] }`. Retire la correction de ces sons **dans tous les projets**.
**200** : la même réponse que `GET`, pour `project_id`.

### GET /api/audio/channels
Liste des noms de canaux (groupes logiques, cf. `audio_output`) déjà utilisés dans au moins un `BlockFlow` — pour peupler un sélecteur plutôt que de taper un nom à la main.
**Réponse 200** : `[str, ...]`

### GET /api/audio/files?dir={relatif}
Parcourt `AUDIO_FILES_DIR` (variable d'env, défaut : le dossier `audio` du dossier de données, cf. `docs/deploy.md`) pour construire un sélecteur de fichier côté navigateur — le backend étant la seule machine à savoir lire le fichier au moment de la lecture, un `<input type="file">` classique ne peut pas servir ici. `dir` est un chemin relatif à `AUDIO_FILES_DIR` (`""` = racine). Ne liste que les dossiers et les fichiers audio (`.mp3 .wav .ogg .flac .aiff .aif .m4a`).
**Réponse 200** : `{ "base": str, "current": str, "parent": str | null, "entries": [{ "name": str, "path": str, "is_dir": bool }, ...] }` — `path` est relatif à `base`, à réutiliser tel quel comme valeur du champ `file` d'un `audio_output`.
**400** si `dir` sort de `AUDIO_FILES_DIR` (traversal).

### POST /api/audio/files/upload
Importe un fichier depuis l'ordinateur de l'opérateur ("Depuis cet ordinateur", même principe que padloom v1) — `multipart/form-data`, champ `file`. Champ optionnel `dir` (dossier relatif, racine par défaut). Jamais d'écrasement : renommage `_1`/`_2`/... en cas de collision de nom. Taille max : `MAX_AUDIO_UPLOAD_MB` (défaut 200 Mo).
**Réponse 201** : `{ "name": str, "path": str, "is_dir": false }` — `path` (relatif à `AUDIO_FILES_DIR`) réutilisable tel quel comme valeur du champ `file`.
**415** si l'extension n'est pas dans `.mp3 .wav .ogg .flac .aiff .aif`, ou si le contenu ne s'ouvre pas : rien n'est gardé, et `detail` dit quoi faire. **413** si le fichier dépasse la limite. **400** si `dir` est invalide.

### POST /api/audio/files/folder
`multipart/form-data` : `dir` (parent, défaut racine), `name`. Crée le dossier. **201** `{ name, path, is_dir: true }`. **400** nom/chemin invalide.

### POST /api/audio/files/move
`multipart/form-data` : `path`, `dir` (destination), `name` (optionnel, renomme). Fichier ou dossier ; jamais d'écrasement. Le chemin est réécrit dans tous les blocs qui le portent : pads, séquences, modèles de vue et versions gardées, de tous les projets. Si la base refuse, le fichier garde son nom. **200** `{ name, path, is_dir, "usage" }`, `usage` ayant la forme ci-dessous : les blocs réécrits, et les scripts à changer à la main. **400** chemin invalide, **409** le nom existe déjà ou le dossier ne se renomme pas (`projection`), **415** extension non audio.

### GET /api/audio/files/usage?path={relatif}
Ce qui joue ce fichier, ou ceux de ce dossier. **200** : `{ "blocks": int, "places": [str, ...], "scripts": [str, ...] }` : le nombre de blocs, où ils sont, et où un script écrit ce nom en entier. **400** chemin invalide.

### DELETE /api/audio/files?path={relatif}
Supprime un fichier ou un dossier vide. **204**. **400** chemin invalide, **409** dossier non vide.

---

## Projection

Les images et les vidéos projetées, la caméra, et l'écran du public (pack `projection`).

### GET /api/projection/usage?name={nom}
Ce qui projette cette image ou cette vidéo. **200** : la même forme que `GET /api/audio/files/usage`.

### GET /api/projection/images
La bibliothèque, commune à tous les projets. **200** : `[{ "id": "projection/affiche.jpg", "name": "affiche.jpg", "url": str, "size": octets }]`. `id` est la valeur du champ `image` d'un bloc `project_image`.

### POST /api/projection/images
`multipart/form-data`, champ `file`. Le type est lu dans le contenu (JPEG, PNG, WebP, GIF), et l'extension enregistrée est la sienne. Jamais d'écrasement : `nom_2`, `nom_3`… ; la même image du même nom n'est pas rangée deux fois. **201** : une ligne comme ci-dessus. **415** si ce n'est pas une image reconnue, **413** au-delà de 30 Mo.

### GET /api/projection/images/{name}
Le fichier. **404** s'il est absent ou n'est pas une image reconnue. À demander par l'`url` donnée plus haut : elle porte la date du fichier, et le navigateur le garde en mémoire.

### DELETE /api/projection/images/{name}
**204**. **404** si l'image n'existe pas. Ce qui est à l'écran n'est pas touché.

### GET /api/projection/videos
Comme `/images`, pour les vidéos. `id` est la valeur du champ `video` des blocs `project_video`, `project_video_loop` et `project_video_black`.

### POST /api/projection/videos?name={nom}
Le corps de la requête **est le fichier** (pas un formulaire) : il est écrit sur le disque à mesure qu'il arrive. Type lu dans le contenu (MP4, WebM, MOV) ; mêmes règles de nom que pour une image. **201** : une ligne comme ci-dessus. **415** si ce n'est pas une vidéo reconnue, dès les premiers octets ; **413** au-delà de 2000 Mo ; **507** si le disque refuse l'écriture. Un envoi refusé ou interrompu ne laisse rien.

### GET /api/projection/videos/{name}
Le fichier, en entier ou par morceaux : une requête `Range` reçoit **206**, ou **416** si elle est hors du fichier. **404** s'il est absent ou n'est pas une vidéo reconnue.

### DELETE /api/projection/videos/{name}
**204**. **404** si la vidéo n'existe pas.

### POST /api/projection/surtitres/decoupe
Corps `{ "texte": str }`. **200** : la liste des surtitres que donnerait ce texte, un par paragraphe ; un tiret seul donne `""`. N'enregistre rien.

Une liste de surtitres est une entité de type `surtitres` : `GET /api/entities/surtitres` rend `[{ "id", "name", "nombre" }]`, et son `data` vaut `{ "texte": str, "taille": 2 à 30, "hauteur": 0 à 100 }`. `taille` est en pour cent de la hauteur de l'écran ; `hauteur` à 0 place le texte en haut, à 100 en bas. Une valeur hors limites y est ramenée. **422** si `texte` n'est pas du texte ou dépasse un million de caractères.

### GET /api/projection/ecrans
Ce que font les écrans ouverts. **200** : `{ "projete": str | null, "ecrans": [{ "etat": "ok" | "charge" | "fini" | "illisible", "son": bool, "camera": str | null, "reglage": bool }] }`. `projete` : le nom du fichier demandé, `"camera"`, `"noir"`, ou `null` si rien ne l'a été depuis le démarrage du serveur. `son` à `false` : le navigateur de cet écran coupe le son tant que personne n'a cliqué dans sa page. `camera` : pourquoi la caméra demandée ne vient pas, `"http"` (page ouverte ni en `localhost` ni en HTTPS), `"autoriser"` (pas encore autorisée), `"refusee"`, `"absente"` ou `"muette"` (elle ne répond pas), sinon `null`. `reglage` à `true` : le panneau de réglage est ouvert sur cet écran. Un écran silencieux depuis six secondes n'est plus listé.

### WebSocket /ws/projection
Ce que doit montrer l'écran. Le serveur envoie l'état entier à la connexion, à chaque changement, et toutes les deux secondes même sans changement : `{ "fond": { "image": url | null, "fondu": secondes }, "surtitre": … }`. `image` à `null` : le noir. `fond` à `null` : rien n'a été demandé depuis le démarrage du serveur, l'écran garde ce qu'il montre.

Pour une vidéo : `{ "fond": { "video": url, "fin": "garde" | "noir" | "boucle", "geste": str, "depuis": secondes, "fondu": secondes } }`. `geste` change à chaque demande, même pour la même vidéo : c'est ce qui la fait repartir. `depuis` : le temps écoulé depuis cette demande, pour qu'un écran qui vient de s'ouvrir la reprenne au bon endroit.

Pour la caméra : `{ "fond": { "camera": true, "fondu": secondes } }`. Chaque écran ouvre celle de son ordinateur ; son image ne passe pas par le serveur.

`surtitre` : `{ "liste": id | null, "n": int, "texte": str | null, "taille": nombre, "hauteur": nombre }`. `texte` à `null` : rien à afficher ; `""` : un surtitre laissé vide exprès. `surtitre` à `null` : rien n'a été demandé depuis le démarrage du serveur, l'écran garde le sien.

L'écran répond à chaque message, et à chaque changement de son côté, par `{ "etat": str, "son": bool, "camera": str | null, "reglage": bool, "surtitre": { "liste": id, "n": int, "visible": bool } | null }`. `etat`, `son`, `camera` et `reglage` (ces deux derniers facultatifs) sont les valeurs de `GET /api/projection/ecrans`. `surtitre`, facultatif, est ce que l'écran affiche : un serveur qui vient de redémarrer y retrouve la place, et l'ignore dès qu'un surtitre a été demandé. Tout autre message est ignoré.

### WebSocket /ws/projection/surtitres?vue={id}
Ce que montre le widget de régie, envoyé au même rythme : `{ "liste": nom | null, "n": int, "total": int, "texte": str | null, "suivant": str | null }`. `suivant` à `null` : fin de la liste. `vue`, facultatif : tant qu'aucune liste n'est lancée, celle du projet de cette vue s'il n'en a qu'une. Cette connexion n'est pas comptée dans `GET /api/projection/ecrans`.

---

## Entités (cible d'un champ `ref`)

Un seul endpoint pour tous les types d'objets référençables depuis un champ de bloc ou de
widget — c'est ce qui permet d'ajouter un type d'entité sans écrire une ligne de frontend
(cf. `backend/entities.py`, tâche R1). Les `kind` sont enregistrés par
`backend/entity_sources.py` pour les trois types du noyau (Device, Vue, Widget) ; tous les autres
sont déclarés par un pack dans son `setup()`.

### GET /api/entities
Les types d'entités déclarés : `[{ "kind": str, "label": str, "fields": [...], "editable": bool,
"page": str|null, "scoped": bool }]`.

`fields` décrit la forme de `data` dans le **même vocabulaire que les champs de bloc** — c'est ce
qui permet au frontend de rendre une page d'édition pour un `kind` qu'il ne connaît pas
(`/entities/<kind>`). `page` est le chemin déclaré par le pack : une page dédiée quand le type en
mérite une (`/fixtures`), sinon la page générique, sinon `null` pour un type qui se liste sans
s'éditer (les groupes audio). `scoped` dit si les enregistrements appartiennent à un projet
(`true`, le cas courant) ou forment une bibliothèque globale partagée par tous les projets
(`false` — les modèles de projecteur) : le noyau ne peut pas le deviner, c'est le pack qui le
déclare. La navigation et la page générique se construisent à partir de ça, elles ne codent aucun
type en dur.

### GET /api/entities/{kind}?project_id={id}
Les entités d'un type, sous une forme unique quelle que soit la table derrière.
**Réponse** : `[{ "id": int|str, "name": str, ... }]`.

`project_id` est optionnel : omis, aucun filtrage par projet. Les clés supplémentaires
servent au filtrage côté client via `field.filter` — un Device renvoie son `kind`, une
Fixture sa `category` et ses `roles`.

Deux `kind` ne sont pas des tables : `audio_channel` (les groupes de lecture déjà utilisés
dans les flows, dont l'`id` **est** le nom, donc une chaîne) et `widget` (tous les widgets du
projet, nommés `Vue — libellé (#local_no)`).

**404** si le `kind` n'est pas enregistré.

### POST /api/entities/{kind}
**Corps** : `{ "name": str, "project_id"?: int|null, "data"?: {} }` — `project_id` à `null` pour une
bibliothèque globale (les modèles de projecteur). `data` passe par le validateur déclaré par le pack
(ex. un rôle dont le décalage dépasse le nombre de canaux est refusé en **422** ; un `channel_count`
absent est déduit). Le noyau, lui, ne regarde pas `data`.
**Réponse 201** : `{ "id", "kind", "name", "project_id", "data" }`.

### GET /api/entities/{kind}/{entity_id}
L'entité avec son `data` exact (le listeur, lui, l'aplatit). **404** si l'id n'existe pas **ou**
s'il désigne une entité d'un autre `kind` — le `kind` fait partie de l'identité depuis que tout
partage une table.

### PATCH /api/entities/{kind}/{entity_id}
**Corps** : tout sous-ensemble de `{ "name", "data" }`. `data` est **remplacé en entier**, jamais
fusionné : sans ça, supprimer une clé serait inexprimable.

### DELETE /api/entities/{kind}/{entity_id}
**204**. Pas de cascade propre : une référence morte est détectée à l'exécution du bloc (cf. DEC-77).

---

## Déclencheurs externes (bindings)

Ce qui déclenche un widget depuis l'extérieur — un pad physique MIDI, une adresse OSC. Remplace le
champ `Widget.midi_binding` de la v1, qui figeait le protocole **et** le nombre : un widget peut
maintenant en porter plusieurs, de `kind` différents. La forme de `config` appartient au pack qui a
déclaré le `kind` ; le noyau ne la valide pas.

### GET /api/bindings?widget_id={id}&kind={kind}
Les deux filtres sont optionnels. **Réponse** : `[{ "id", "widget_id", "kind", "config" }]`.
Les bindings d'un widget sont aussi renvoyés avec lui par `GET /api/widgets/{id}`.

### POST /api/bindings
**Corps** : `{ "widget_id": int, "kind": str, "config": {} }`. **404** si le widget n'existe pas.
Pour `kind: "midi"`, `config` vaut `{ device_id, message: "note"|"control_change", note?,
controller?, channel }` — la forme que renvoie `POST /api/midi/devices/{id}/learn`.

### PATCH /api/bindings/{binding_id}
**Corps** : `{ "config": {} }`.

### DELETE /api/bindings/{binding_id}
**204**. Les bindings d'un widget sont supprimés avec lui.

## Devices (sorties DMX/OSC/MIDI)

### GET /api/devices/kinds
Les `kind` de Device que les packs installés savent piloter : `{ "<kind>": "<libellé>" }`. Le
noyau n'en connaît aucun — il expose ce que les packs ont déclaré. Un kind absent de cette liste
peut tout de même être créé (chaîne libre, R3) ; il n'aura simplement aucun transport.

### GET /api/devices?project_id={id}
Liste des devices du projet.

### POST /api/devices
**Corps** : `{ "name": str, "kind": "dmx_artnet"|"dmx_usb"|"osc"|"midi", "config"?: {}, "project_id": int }`
`config` selon `kind` : Art-Net `{host, universe}` · USB `{port}` · OSC `{host, port}` · MIDI `{port_name, hardware_profile?}` — `hardware_profile` (un de `apc_mini_mk2`, `launchpad_x`, `launchpad_mini`, `launchpad_mk2`, `launchpad_pro`) détermine l'encodage SysEx du retour LED (cf. `style.fixture_id` sur Widget, DEC-47) ; sans profil reconnu, une palette approximative est utilisée.
**Réponse 201** : le device créé.

### GET /api/devices/{device_id}
**404** si absent.

### PATCH /api/devices/{device_id}
**Corps** : tout sous-ensemble de `{ "name", "config" }` (le `kind` ne se modifie pas après création).

### DELETE /api/devices/{device_id}
**Réponse 204** — supprime aussi en cascade les `Fixture` qui référencent ce device.

### GET /api/dmx/devices/{device_id}/state
État courant du buffer DMX du device (512 valeurs, canal 1 à l'index 0) — pour l'état initial du Player au chargement, avant que le WebSocket ne prenne le relais en direct (cf. `backend/outputs/dmx.py::get_channels`). Buffer en mémoire process, pas persisté : toujours à zéro juste après un redémarrage du serveur, même si des Scenes existent. La lumière d'avant se remet par le WebSocket de la *Table lumière*, ci-dessous.
**Réponse 200** : `[int, ...]` (512 entrées)
**404** si le device n'existe pas.

### GET /api/dmx/patch-alerts?project_id={id}
Les projecteurs du projet qui se marchent dessus : ceux qui partagent des canaux sur un même device, ceux qui dépassent 512, puis les groupes à la même adresse. Une liste vide si tout va bien.
**Réponse 200** : `[{ "projecteurs": [id, ...], "texte": str, "a_corriger": bool }]`. `texte` est la phrase à afficher. `a_corriger` est faux quand les projecteurs ont le même canal de base et les mêmes rôles, un partage souvent voulu.

### GET /api/dmx/in-place?project_id={id}
La lumière en place sur les projecteurs du projet, sous la forme d'une mémoire : tous leurs canaux, éteints compris, à la valeur demandée avant le général.
**Réponse 200** : `[{ "device_id": int, "channel": 1-512, "value": 0-255 }]`.

### WebSocket /ws/dmx/preview
L'essai d'une mémoire depuis la page *Mémoires*. À la fermeture de la connexion, le serveur rend la lumière d'avant.

**Page → serveur** : `{ "canaux": { "<device_id>": { "<1-512>": 0-255 } } }`, la mémoire entière à chaque fois. Seuls les canaux qui ont changé depuis le message précédent partent ; ceux qui n'y sont plus reviennent à leur valeur d'avant. Un canal repris entre-temps par un autre envoi n'est ni renvoyé, ni rendu.
**Serveur → page**, après chaque message : `{ "erreur": str, "general": 0..1 }`. `erreur` est vide si tout est parti. Un message mal formé n'est pas exécuté du tout.

### WebSocket /ws/dmx/table/{device_id}
La page *Table lumière*. La connexion est refusée si le device n'existe pas ou n'est pas un périphérique DMX.

**Serveur → page** : l'état complet, tout de suite, puis à chaque changement (20 fois par seconde au plus), et au moins toutes les deux secondes :
`{ "sortie": [512 × 0-255], "demande": [512 × 0-255], "tenus": { "<device_id>": [canal, ...] }, "general": 0..1, "aveugle": bool, "avant": [{ "date": float, "canaux": int, "general": 0..1 }], "recu": int, "erreur": str }`.
`sortie` est ce qui part vers les projecteurs, `demande` la même chose avant le général. `tenus` : les canaux changés par la table et que rien n'a repris, sur tous les périphériques. `avant` : les lumières notées avant un redémarrage du serveur, la plus récente d'abord ; `date` en secondes depuis 1970, `canaux` le nombre de canaux allumés, tous périphériques ensemble. `recu` : le `n` du dernier ordre exécuté. `erreur` : pourquoi le dernier ordre a échoué, vide sinon.

**Page → serveur** : `{ "n": int, "canaux": { "<1-512>": 0-255 }, "rendre": bool, "remettre": float | null, "ecarter": bool }`. Seul `n` est attendu, le reste est facultatif. `canaux` règle ces canaux ; `rendre` remet ensuite tous ceux que la table tient sur ce périphérique à leur valeur d'avant. `remettre` remet la lumière d'avant qui porte cette `date`, sur tous ses périphériques, avec son général ; une date inconnue est ignorée. `ecarter` oublie toutes les lumières proposées. Un ordre mal formé n'est pas exécuté du tout.

### GET /api/midi/ports
Détection réelle des ports MIDI de sortie disponibles sur la machine (`mido.get_output_names()`) — pour peupler le sélecteur de port dans le formulaire Device plutôt que de saisir un nom à la main. Liste vide si rien n'est branché.
**Réponse 200** : `[str, ...]`

### GET /api/dmx/ports
Détection réelle des ports série disponibles sur la machine (`serial.tools.list_ports.comports()`) — pour le champ `port` d'un device `dmx_usb` (adaptateurs Enttec DMX USB Pro et compatibles).
**Réponse 200** : `[str, ...]`

### POST /api/simu/import
Valide un projet du simulateur lumière (pack `simu`) et le renvoie au format courant (`v: 2`). Corps : le JSON du projet tel qu'il est enregistré. Un fichier `v: 1` est migré : chaque mémoire (`cues`) reçoit un `id` (`t1`, `t2`…), et une mémoire qui reprend le nom d'une mémoire précédente reçoit `de` (l'`id` de celle-ci). Rien n'est enregistré. Le champ `modeles` d'un fichier sorti par **Exporter…** (les objets 3D importés) n'est pas accepté ici : la page le retire et envoie chaque objet par `POST …/modeles`.
**Réponse 200** : le projet, format décrit dans `docs/packs/simu.md`.
**422** si la version est inconnue, ou si un champ manque, est en trop ou hors bornes (`detail` nomme le premier, ex. `Projet invalide (fx.0.t) : …`).

### GET /api/simu/exemple
Le projet d'exemple du simulateur (*Rhinocéros (essai)*, deux mémoires), au format courant.
**Réponse 200** : le projet.

### GET /api/simu/projets/{project_id} · PUT /api/simu/projets/{project_id}
Le spectacle du projet padloom2 `project_id` : un seul par projet, rangé dans le projet et emporté par son export (`GET /api/projects/{id}/export`). À la première lecture, il est créé vide (un plateau, une mémoire), sous le nom du projet. `PUT` corps : le projet entier, validé avant d'être enregistré.
**Réponse 200** : le projet (`GET`), `{ "enregistre": "2026-12-19T14:57:17" }` (`PUT`).
**404** si le projet padloom2 n'existe pas. **422** si le projet est refusé (`detail` comme pour l'import) : rien n'est enregistré.

### GET /api/simu/projets/{project_id}/versions · POST /api/simu/projets/{project_id}/versions
Les versions gardées (la plus récente en tête), ou en garder une de l'état enregistré. `POST` corps : `{ "nom": "Lecture mardi" }` (facultatif). L'`id` d'une version est sa date : il ne change pas quand le projet est exporté puis importé.
**Réponse 200** (`GET`) : `[{ "id": "20261219-145717", "nom": "Lecture mardi", "date": "2026-12-19T14:57:17", "rendus": ["20261219-145717 rhinoceros-essai.pdf"] }]`. **201** (`POST`) : `{ "id": "…" }`.

### PATCH /api/simu/projets/{project_id}/versions/{id}
Renomme une version. Corps : `{ "nom": "Lecture mardi" }` (vide = sans nom). L'`id` ne change pas, ses rendus restent rattachés.
**Réponse 200** : `{ "id": "20261219-145717", "nom": "Lecture mardi" }`. **404** si la version n'existe pas.

### POST /api/simu/projets/{project_id}/versions/{id}/restaurer
Remet une version en état courant, après avoir gardé l'état d'avant en version (« avant retour à … »).
**Réponse 200** : le projet restauré. **404** si la version n'existe pas.

### POST /api/simu/projets/{project_id}/rendus?nom=rhinoceros.pdf
Garde une image ou un PDF calculé par la page, dans le projet. Corps : les octets du fichier. Il est rattaché à la dernière version si elle est identique à l'état enregistré, sinon à une version « envoi » créée pour lui. Extensions acceptées : `.png`, `.jpg`, `.pdf`, `.json`. Un nom déjà pris dans cette version reçoit un suffixe `-2`, `-3`… `&tableau=t3` (facultatif) en fait l'image de référence de la mémoire `t3`.
**Réponse 201** : `{ "version": "20261219-145717", "fichier": "20261219-145717 rhinoceros.pdf" }`.
**422** pour une autre extension.

### GET /api/simu/projets/{project_id}/references
L'image de référence de chaque mémoire qui en a une : la dernière envoyée avec `tableau=`.
**Réponse 200** : `{ "t3": "20261219-155606 la-place-en-fete-b-reference.jpg" }` (`{}` si aucune).

### GET /api/simu/projets/{project_id}/rendus/{fichier}
Le fichier gardé, avec son type (`image/png`, `application/pdf`…). **404** s'il n'existe pas.

### POST /api/simu/projets/{project_id}/modeles?nom=Fauteuil
Garde un objet 3D dans le projet. Corps : les octets du fichier `.glb`, 10 Mo au plus. Le même fichier envoyé deux fois n'est gardé qu'une fois. Seuls l'en-tête et la taille sont vérifiés ici ; c'est la page qui lit la forme et refuse un fichier qu'elle ne sait pas montrer.
**Réponse 201** : `{ "hash": "8d91ff99…" }`, l'empreinte (SHA-256) à mettre dans le champ `m` d'un élément de type `modele`.
**404** si le projet n'existe pas. **422** si ce n'est pas un `.glb` complet, ou s'il est trop lourd : rien n'est gardé.

### GET /api/simu/projets/{project_id}/modeles/{hash}
Le fichier `.glb` (`model/gltf-binary`). **404** s'il n'est pas dans ce projet.

Le spectacle, ses versions et ses images sont aussi des objets du projet, de sortes `simu_show`, `simu_version` et `simu_render` (et `simu_modele` pour les objets 3D importés) : `GET /api/entities/simu_render?project_id=…` les liste (identifiant et nom seulement, jamais l'image).

**Les salles** (`simu_salle`) n'appartiennent à aucun projet : elles passent par les routes génériques des entités, sans `project_id`. `GET /api/entities/simu_salle` rend chaque fiche entière : `{id, name, nom, W, D, H, sol, fond, fx, gu, roles}` (`fx` : les projecteurs, `gu` : les guirlandes, au format du spectacle mais sans `fixture_id` ; `gu` absent sur une fiche enregistrée avant les guirlandes ; `roles` : les rôles DMX par `id` de projecteur). `POST`, `PATCH` et `DELETE` comme pour toute entité ; une fiche invalide (sol inconnu, nom vide) est refusée en **400**. L'export d'un projet ne les emporte pas.

### WebSocket /ws/simu
Le direct du simulateur (pack `simu`). Sous `/ws` et pas `/api`, comme le canal des Players, mais
séparé de lui. Le client n'envoie rien. À la connexion : l'état complet, `{ "signal": true,
"univers": { "0": [512 valeurs 0-255], … } }`. Ensuite, au plus 40 messages par seconde et
seulement quand quelque chose a changé : `signal` toujours, `univers` (tous les univers reçus) si
un niveau a bougé, `osc` (`[["/simu/tableau", [2]], …]`, les commandes reçues depuis le message
précédent) s'il y en a. `signal` passe à `false` après 1,5 s sans trame Art-Net.

L'Art-Net est écouté sur `127.0.0.1:SIMU_ARTNET_PORT` (6454), l'OSC sur
`127.0.0.1:SIMU_OSC_PORT` (9001) ; `0` coupe une écoute.

### Entrée OSC (INPUTS-01, DEC-71)
Le serveur écoute un port UDP (`OSC_IN_PORT`, défaut 9000, `0` = inactif ; un port occupé désactive l'entrée sans empêcher le démarrage). Un message (ou bundle) OSC déclenche le flow de chaque widget dont le nœud `trigger` porte `data.osc_address` (chaîne commençant par `/`, jokers `fnmatch` `*` `?` `[]`), avec le contexte `{ v, previous_v, address, args, widget_id, view_id, project_id, trigger_source: "osc" }` (`v` = premier argument numérique borné 0..1, 1 sans argument ; `previous_v` = la valeur précédente de cette adresse, `null` au premier message). Même règle des Vues actives que le MIDI ; « le dernier gagne » par adresse pendant qu'un flow tourne. L'index des adresses est reconstruit au plus tard 2 s après un changement de flow.

### GET /api/osc/status
**Réponse 200** : `{ "port": int|null }` — port d'écoute, `null` si l'entrée est inactive.

### POST /api/osc/learn?timeout={secondes}
Attend le prochain message OSC reçu (sans le dispatcher) : **200** `{ "address": str, "args": [...] }`, **408** si rien dans le délai, **409** si l'entrée est inactive.

### POST /api/midi/devices/{device_id}/learn?timeout={secondes}
"MIDI Learn" (cf. `docs/packs/midi.md`) : ouvre une écoute réelle sur le port d'entrée du Device (`config.port_name`) et attend le **prochain appui** (note_on vélocité>0, ou control_change valeur>0) — un relâchement (note_off, vélocité/valeur 0) est ignoré, l'attente continue. `timeout` par défaut 10s. Ne fait qu'écouter et renvoyer la liaison détectée : c'est à l'appelant de la sauvegarder ensuite via `POST /api/bindings` (`kind: "midi"`). Si `config.hardware_profile` du Device est une famille Launchpad (`launchpad_x`/`launchpad_mini`/`launchpad_mk2`/`launchpad_pro`), le SysEx de bascule en "Programmer Mode" est renvoyé automatiquement à chaque (ré)ouverture du port — première écoute, et reconnexion après un débranchement (cf. `.dev/DECISIONS.md` DEC-31) — l'utilisateur n'a jamais à le faire à la main.
**Réponse 200** : `{ "device_id": int, "message": "note"|"control_change", "note": int|null, "controller": int|null, "channel": int }`
**400** si le device n'est pas de type `midi`, ou n'a pas de `config.port_name`.
**408** si rien n'est reçu dans le délai imparti.

---

## Live (WebSocket temps réel — Player)

### WS /ws
Un seul canal, pas d'authentification ni de filtrage par device (outil local/LAN de confiance). Un client déconnecté est simplement retiré de la liste au prochain envoi manqué (`backend/live.py`).

**Message client → serveur** : `{"type": "hello", "view_id": int, "again"?: bool}` (`again` : vrai si cette page s'était déjà déclarée, donc au retour d'une coupure) — le Player l'envoie dès l'ouverture de sa connexion (et à chaque reconnexion, y compris après un `view_changed`) pour déclarer quelle Vue il affiche. Sert à scoper la résolution d'un appui physique MIDI (un `Binding` de kind `midi`) aux Vues réellement affichées à l'écran — plusieurs connexions peuvent déclarer des Vues différentes (plusieurs écrans) ; repli permissif sur toutes les Vues si aucun Player n'est connecté du tout (cf. `.dev/BUGS.md` BUG-013). Déclenche aussi, la première fois que cette Vue devient affichée (0 → 1 connexion), l'exécution de `View.init_script` s'il est configuré (cf. §Vues) — avant la resynchro LED/faders ci-dessous. Tout autre message client est ignoré sans erreur.

Messages diffusés (serveur → client) :
- `{"type": "dmx_state", "device_id": int, "channels": {"<canal>": <valeur>, ...}}` — après chaque envoi DMX réel réussi (`dmx_output`, `recall_scene`, cible device fixe ou sélection). `channels` ne contient que les canaux modifiés par cet envoi, pas tout le buffer.
- `{"type": "sequence_tick", "sequence_id": int, "position": float, "total_duration": float, "paused": bool}` — toutes les 50 ms tant qu'une séquence tourne, y compris en pause (tête de lecture figée, en secondes).
- `{"type": "sequence_block_fired", "sequence_id": int, "block_id": str}` — au moment où un bloc démarre.
- `{"type": "sequence_finished", "sequence_id": int}` — fin naturelle, arrêt explicite ou panic.
- `{"type": "widget_triggered", "widget_id": int}` — à chaque `POST /api/widgets/{widget_id}/trigger`, **et** à chaque appui physique sur un contrôle MIDI ou OSC lié (cf. §Déclencheurs externes) qui a résolu un widget, avant que son flow s'exécute — même diffusion dans tous les cas, le Player n'a rien à savoir de l'origine du déclenchement.
- `{"type": "view_changed", "view_id": int}` — après chaque exécution du bloc `switch_view` (§Blocs). Le Player écoutant ce canal navigue automatiquement vers cette vue si ce n'est pas déjà la sienne (`frontend/src/routes/player/[id]/+page.svelte`) — sans ce message, "changer de mode" ne changeait rien à l'écran (cf. `.dev/BUGS.md` BUG-004).
- `{"type": "widget_value", "widget_id": int, "v": float}` — après un `POST /api/widgets/{widget_id}/trigger` dont le `context` porte `v` (widget continu bougé à l'écran : les autres écrans suivent, ● Enregistrer l'entend), après chaque message OSC qui a résolu un widget, et après un appui physique sur un contrôle MIDI **de type `control_change`** (fader/knob) lié à un widget continu (slider/knob). `v` est la position normalisée (0..1) du contrôle physique, ou `ctx["shown_v"]` si un bloc du flow l'a écrite (geste retenu par `soft_takeover`) ; le widget slider/knob correspondant à l'écran se met à jour pour la refléter, sauf s'il est en cours de manipulation à la souris (signalé par François : sans ça, l'appui physique fonctionnait mais l'affichage ne suivait jamais la position réelle du fader). Aussi à l'ouverture d'une vue, après un *Panic* et après un bloc de niveau à valeur fixe, pour les faders de général et de submaster, et à l'ouverture d'une vue pour les faders derrière un `soft_takeover` : le message porte alors `"from_block": true`, ce n'est pas un geste et ● Enregistrer l'ignore. Jamais diffusé pour une liaison de type `note` (pas de "position" continue à afficher pour un simple appui).
- `{"type": "widget_color", "widget_id": int, "color": str}` — après chaque exécution du bloc `set_color` (§Blocs). Le widget correspondant (pad, couleur, ...) affiche cette couleur immédiatement, en plus de sa couleur statique configurée (`style.color`, réglable depuis l'inspecteur de vue) — reprend cette dernière au prochain chargement de page, pas de persistance (cf. `.dev/DECISIONS.md` DEC-12).
- `{"type": "audio_progress", "widget_id": int, "channel": str, "file": str, "elapsed": float, "duration": float, "start": float, "end": float, "level": float, "paused": bool, "finished"?: true}` — toutes les 0.25s pendant une lecture déclenchée avec un `widget_id` (`ctx["widget_id"]`, propagé jusqu'au bloc `audio_output`), pour les widgets Meter/AudioPlayer. `file` (chemin tel que configuré sur le bloc `audio_output`) permet à un widget passif de savoir QUOI charger (waveform/métadonnées) sans fichier pré-configuré de son côté. `start`/`end` : le passage joué, en secondes dans le fichier (0 et `duration`, sauf pour `audio_excerpt`) ; `elapsed` est toujours une position dans le fichier. `speed` : la vitesse de lecture (1 = normale), par laquelle diviser une durée du fichier pour avoir le temps à attendre. Absents du message de fin. `level` : crête (0..1) sur la dernière tranche de 0.25s. `paused` : distingue un pad en pause (AUDIO-BANK-01) d'un passage silencieux (`level` bas dans les deux cas). Un dernier message avec `finished: true` (`level`/`elapsed` à 0) est diffusé à la fin — lecture terminée naturellement ou annulée (nouvelle lecture exclusive sur le même canal) — pour que les widgets effacent leur affichage. Meter surveille un **groupe de lecture** (`style.channel`, cf. inspecteur de vue) ; AudioPlayer surveille un **pad** (`style.source_widget_id`, vide = la dernière lecture active toutes sources confondues — repris de padloom v1, cf. `.dev/DECISIONS.md` DEC-39) plutôt qu'un groupe. Ces deux règles de résolution vivent depuis R2 dans le widget concerné (`lib/widgets/meter/`, `lib/widgets/audioplayer/`) et non plus dans le composant de rendu générique. Un pad `audio_bank_play` (AUDIO-BANK-01) se surveille lui-même (`audioProgress[widget.id]`, le bloc diffuse toujours son propre `widget_id`) pour sa propre couleur lecture/pause.

---

## Fixtures, modèles de projecteurs, mémoires — via `/api/entities` (R3)

Ces trois types d'objets n'ont plus de table ni de routeur à eux : ce sont des `Entity` de `kind`
`fixture`, `fixture_profile` et `scene` (cf. §Entités). Les chemins `/api/fixtures`,
`/api/fixture-profiles` et `/api/scenes` **n'existent plus**.

| Avant | Maintenant |
|---|---|
| `GET /api/fixtures?project_id=N` | `GET /api/entities/fixture?project_id=N` |
| `POST /api/fixtures {name, device_id, base_channel, roles, category, project_id}` | `POST /api/entities/fixture {name, project_id, data: {device_id, base_channel, roles, category}}` |
| `PATCH /api/fixtures/{id}` | `PATCH /api/entities/fixture/{id} {name?, data?}` — `data` remplacé en entier |
| `DELETE /api/fixtures/{id}` | `DELETE /api/entities/fixture/{id}` |
| `/api/fixture-profiles` | `/api/entities/fixture_profile` (`project_id: null`, bibliothèque globale) |
| `/api/scenes` | `/api/entities/scene` |

Le **listeur** d'un `kind` aplatit `data` à côté de `id`/`name` : `GET /api/entities/fixture`
renvoie donc `{ "id", "name", "device_id", "base_channel", "roles", "category" }`, comme l'ancien
`GET /api/fixtures`. Seules les écritures changent de forme.

La validation n'est pas perdue : elle est déclarée par le pack avec le `kind` (cf. §Entités,
`POST`). Un décalage de rôle négatif ou supérieur au nombre de canaux d'un modèle reste un **422**,
un `channel_count` absent est toujours déduit du plus grand décalage + 1, et un `device_id`
inexistant sur une fixture reste un **404**.

Ce qui est perdu, assumé (cf. `.dev/DECISIONS.md` DEC-77) : la clé étrangère fixture → device. Une
fixture qui pointe un device supprimé s'écrit sans erreur ; c'est le bloc qui s'en aperçoit à
l'envoi. La cascade de suppression passe désormais par le **projet**, plus par le device.

`category` reste du texte libre (pas de vocabulaire fixe : « Face », « PAR », « Lyre ») — utile au
regroupement dans la page, sans signification pour l'exécution des blocs. Une fixture créée depuis
un modèle en **copie** les rôles : rien n'est lié ensuite (DEC-66).

---

## Séquences (timeline de blocs — cf. DEC-58)

Une séquence est une timeline de **blocs de la bibliothèque** positionnés dans le temps : à l'instant `start`, le bloc `type` est exécuté avec `config`, exactement comme s'il était posé sur un pad (mêmes champs, mêmes sorties `error`, mêmes Devices/Scenes référencés). Timing par `loop.call_at` sur l'horloge monotone : écart mesuré entre blocs ≈ 1 ms, sans dérive (latence de départ constante ≈ 20 ms, le `PREROLL`).

**Corps (création)** : `{ "name": str, "project_id": int, "tracks": [{ "id": str, "name"?: str, "muted"?: bool, "color"?: str }], "blocks": [{ "id": str, "track_id": str, "name"?: str, "timing_mode"?: "absolute"|"relative", "start"?: float, "duration"?: float, "relative_to"?: str, "relative_offset"?: float, "type": str, "config"?: {} }] }`.
- `timing_mode: "relative"` : `start` (ignoré en entrée) est recalculé = fin de `relative_to` (`start + duration`) + `relative_offset`, jamais avant 0 ; les chaînes de blocs relatifs sont résolues, et `start` est toujours à jour dans la réponse et en base. Un bloc `relative` qui pointe vers un bloc inconnu, une piste inconnue, des ids dupliqués ou une dépendance circulaire → **422**.
- **Fondu par défaut = durée du bloc** pour `dmx_channels`, `dmx_roles`, `recall_scene` et `audio_set_volume` si `config.fade` est absent (`fade: 0` explicite = instantané). `recall_scene_up_down` garde toujours ses deux temps ; repris en cours de bloc (pause, saut), chacun ne dure que ce qui en reste. Une piste `muted` n'est jamais jouée.

- `GET /api/sequences?project_id=` · `POST /api/sequences` · `GET|PATCH|DELETE /api/sequences/{id}` (`PATCH` : `name`/`tracks`/`blocks`, listes remplacées en entier ; `DELETE` arrête la séquence si elle tourne) · `POST /api/sequences/{id}/duplicate`.
- `POST /api/sequences/{id}/play` : corps optionnel `{ "loop"?: bool, "from_pos"?: float }`. Relance depuis `from_pos` si déjà en cours. Renvoie le statut.
- `POST /api/sequences/{id}/stop` (204) : arrête la séquence **et les blocs en cours** (un son lancé par elle est coupé) ; sans effet si elle ne tourne pas.
- `POST /api/sequences/{id}/seek` : `{ "position": float }` — coupe les blocs en cours, saute les blocs passés, reprend à cette position (un bloc `audio_output` en cours reprend au bon endroit, un fondu ne dure plus que ce qui reste).
- `POST /api/sequences/{id}/pause` · `POST /api/sequences/{id}/resume` : fige la séquence à sa position / la reprend de là. Les sons en cours sont mis en pause (**au niveau de leur canal** : tout ce qui joue sur ce canal se fige), les autres blocs en cours (un fondu) sont interrompus et repartent de ce qui leur reste à la reprise. Un `seek` pendant la pause déplace le point de reprise ; `stop` pendant la pause coupe aussi les sons. Renvoient le statut.
- `GET /api/sequences/{id}/status` : `{ "running": bool, "paused": bool, "position": float, "total_duration": float, "loop": bool }` (`running` reste vrai en pause).

Fin naturelle : les blocs encore en cours (un son plus long que sa durée déclarée) continuent. `loop` recommence sans dérive cumulée ; une séquence vide en boucle se termine aussitôt. **`panic` arrête toutes les séquences** ; arrêter ou déplacer une séquence arrête aussi les effets lancés par ses blocs (y compris depuis un de leurs propres blocs). Depuis un pad ou un script : bloc `play_sequence` / `await pl.sequence.play(id, loop=False)` et `await pl.sequence.stop(id)`.

Éditeur visuel : page **Séquences** du frontend (cf. `docs/user-guide.md` §5ter). Pas encore (cf. `.dev/TASKS.md` SEQ-03) : widget « moniteur de séquence » dans le Player. Équivalents script : `await pl.sequence.pause(id)` / `resume(id)`.

## Blocs bibliothèque (blocs perso — fichiers Python, pas de modèle en base)

Un bloc bibliothèque est un fichier `backend/blocks/library/<kind>.py` — le fichier
EST la donnée, qu'il soit créé à la main ou via l'éditeur intégré (`/blocks-library`).
Contrat du fichier : un dict `BLOCK` (métadonnées) et une fonction
`async def run(ctx: dict, config: dict, pl) -> str | None` qui retourne le handle
de sortie à déclencher. `pl` expose `pl.audio.play/stop/pause/resume/seek/set_volume`
(accepte `linked_task`, cf. DEC-20), `pl.audio.preload(file)`, `pl.sequence.play(id, loop, from_pos)`/`stop(id)`, `pl.panic()`, `pl.wait(seconds)` (delay annulable par `panic`), `pl.dmx.send(device_id, channel_values, fade=0.0)` (un fondu interrompu par un autre envoi ou par `panic` lève `CancelledError` : le flow s'arrête là, sans émettre `success`), `pl.midi.send`, `pl.osc.send`,
`pl.http.call` — résolution des Devices par référence, comme les blocs migrés
(cf. `.dev/DECISIONS.md` DEC-15) ; `pl.session` (session SQLAlchemy directe, pour ce
que la façade ne couvre pas — ex. requêtes `Fixture`/`Scene`, cf. DEC-19) ;
`pl.fire(handle)` (déclenche une sortie avant la fin du bloc, ex. `on_start` pendant
une lecture audio, cf. DEC-20) ; `pl.call(widget_id, method, **context)` (déclenche
un point d'entrée nommé — nœud `call_entry` — du `BlockFlow` d'un AUTRE widget) ;
`pl.call_local(local_no, method, **context)`/`pl.widget_id(local_no)` (même chose,
en ciblant le widget par son `local_no` — numéro court propre à la vue COURANTE,
affiché au survol d'un widget dans l'éditeur — plutôt que son id global, plus
pratique à retaper dans un script quand celui-ci grossit sans fin ; lève `ValueError`
si aucun widget de ce `local_no` n'existe dans la vue).
Pour ce qui reste hors façade (diffusion WebSocket, sélection courante de
Fixtures...), un bloc importe directement les modules concernés (`live`,
`console_state`...) — pas de deuxième façade pour des usages internes à un seul
bloc, cf. DEC-21.
Vocabulaire de champs **figé à huit types** (cf. `CAHIER_DES_CHARGES.md` §2, invariant 4) :
`text`, `number`, `bool`, `select`, `color`, `json`, `python`, `ref`. En ajouter un se discute
explicitement — c'est ce qui garantit qu'un nouveau bloc n'oblige jamais à modifier le frontend.
`audio_file_select` subsiste en exception documentée (navigateur de fichiers avec envoi, pas une
liste).

`ref` désigne un `entity` — un `kind` de `GET /api/entities/{kind}` — et remplace les six
sélecteurs d'entité de la v1 plus `audio_channel_select`. Options : `"multi": true` (stocke une
liste d'ids), `"creatable": true` (autorise une valeur absente de la liste, ex. un groupe audio
pas encore utilisé), `"filter": {"attribut": [valeurs]}` (ne propose que les entités dont cet
attribut a l'une des valeurs — remplace `device_kinds`, ex. `{"kind": ["dmx_artnet", "dmx_usb"]}`).

N'importe quel champ peut porter `"hint": "..."` (texte d'aide sous le champ, cf. DEC-20) ; si un champ `ref`
a le droit de rester vide, son aide commence par « Vide » (« Vide = … »), sinon la vérification avant
spectacle le signale ; un
`text` peut porter `"multiline": true` (remplace l'ancien type `textarea`) ; un `number` des bornes
`"min"`/`"max"` ; un `select` des `"option_labels": {"valeur": "Libellé affiché"}` (la valeur
stockée ne change pas, seul l'affichage, cf. DEC-63). Un `json` qui est une liste de dictionnaires peut
porter `"columns": [{"key", "label", "type": "text"|"number"|"select", "options"}]` : il s'édite alors
en tableau (popup) au lieu de JSON brut ; avec exactement deux colonnes (la clé, puis la valeur) le champ peut aussi
être un objet clé -> valeur, une ligne par entrée (deux lignes de même clé sont refusées), le format stocké reste le même (deux boutons « Éditer le tableau » / « Éditer le JSON » ouvrent chacun une popup, le texte d'aide `hint` n'apparaît que dans ces popups pour
repasser au texte). `python` : éditeur CodeMirror avec coloration syntaxique et
autocomplétion `pl.*` (même composant que `View.init_script`), affiché en compact dans le panneau
avec un bouton "Agrandir" ouvrant une popup plus large pour éditer confortablement — cf. bloc
`script` plus bas.

```python
BLOCK = {
    "kind": "mon_bloc",          # doit correspondre au nom du fichier (mon_bloc.py)
    "label": "Mon bloc",
    "category": "Perso",
    "fields": [
        {"key": "message", "label": "Message", "type": "text", "default": ""}
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    ctx["message"] = config.get("message")
    return "default"
```

### GET /api/block-library
**Réponse 200** : `{ "blocks": [BlockLibraryMeta], "errors": {"<fichier>": "<message>"} }`.
`errors` liste les fichiers présents sur disque mais invalides (édités à la main hors
de l'éditeur) — ignorés du catalogue plutôt que de bloquer les autres blocs.

Installé en paquet (commande `padloom2`), le fichier d'un bloc écrit par ces routes va toujours dans
`<dossier de données>/blocks/`, jamais dans `packs/` : `pack` est ignoré à la création (le bloc
compte pour `base`). Les blocs de pack y sont en lecture seule (`readonly: true` dans leur
`BlockLibraryMeta`) : `PUT`, `move` et `DELETE` répondent **400**, et
`POST /api/block-library/{kind}/personalize` en fait une copie modifiable. Une copie au même nom
écrite avant cela (anciennes versions) remplace encore l'original, et son `DELETE` le fait revenir.
Ci-dessous, les **400** propres à ce cas.

### POST /api/block-library
**Corps** : `{ "kind": str, "source": str, "pack"?: str }`. `pack` : le dossier `packs/<pack>/blocks/` où écrire le fichier (défaut `base`, **400** si le pack n'existe pas). `kind` : minuscules/chiffres/underscores,
3-64 caractères, doit commencer par une lettre, ne doit pas être un kind natif déjà
utilisé (`dmx_output`, `script`...), ni un fichier déjà existant.
**Réponse 201** : `{ "meta": BlockLibraryMeta, "source": str, "error": null }`.
**400** si le kind est invalide/en collision, ou si `source` ne déclare pas
`BLOCK['kind'] == kind` ou est invalide (le fichier n'est alors pas créé).

### POST /api/block-library/{kind}/personalize
Sans corps. Copie le bloc sous le premier nom libre parmi `<kind>_perso`, `<kind>_perso2`… : le code
est le même, avec le nouveau `kind`, « (perso) » ajouté au `label`, `"pack": "<pack d'origine>"` dans
`BLOCK` (la copie est rangée dans ce pack), et les imports relatifs `from ..` réécrits en
`from packs.<pack>`. La copie va dans le dossier de données en paquet installé, dans
`packs/<pack>/blocks/` depuis une copie du dépôt. Les flows qui emploient l'original ne changent pas.
**Réponse 201** : comme `POST /api/block-library`, pour la copie (`readonly: false`). **404** si le
bloc n'existe pas.

### POST /api/block-library/{kind}/move
**Corps** : `{ "pack": str }`. Déplace le fichier du bloc vers `packs/<pack>/blocks/`.
**Réponse 200** : comme `POST /api/block-library`. **400** si le pack n'existe pas, s'il a déjà un
fichier du même nom, ou si le bloc ne se recharge pas depuis le nouveau pack (fichier remis en place),
et toujours en paquet installé. **404** si le bloc n'existe pas.

### GET /api/block-library/{kind}
**Réponse 200** : `{ "meta": BlockLibraryMeta | null, "source": str, "error": str | null }`
(`meta`/`error` reflètent l'état de `errors` ci-dessus si le fichier est cassé).
**404** si aucun fichier `{kind}.py` n'existe.

### PUT /api/block-library/{kind}
**Corps** : `{ "source": str }`. **400** et rollback (fichier précédent restauré) si le
nouveau code est invalide ou ne déclare plus `BLOCK['kind'] == kind`, et en paquet installé pour un
bloc fourni par un pack. **404** si absent.

### DELETE /api/block-library/{kind}
**Réponse 204**. **404** si absent. **400** en paquet installé pour un bloc fourni par un pack.

### POST /api/block-library/reload
Recharge tout le catalogue depuis le disque (fichiers ajoutés/modifiés à la main hors
de l'app). **Réponse 200** : même forme que `GET /api/block-library`.

---

## Macros

Une macro est un script Python gardé sous un nom, qui pose des vues et des widgets avec les
verbes de `pl` (cf. `docs/pl.md`, section « Construire »).

**Son CRUD n'a pas d'endpoint à lui** : c'est une `Entity` de kind `macro`, donc
`GET/POST/PATCH/DELETE /api/entities/macro[/{id}]`, avec le script dans `data.code`. Le kind est
déclaré par le noyau (`entity_sources.py`) et non par un pack : ce qu'une macro manipule — vues,
widgets, flows, liaisons — est le noyau, et aucun domaine n'entre en jeu.

### POST /api/macros/{macro_id}/run
Exécute la macro. **Réponse 200** :

```json
{ "ok": true, "output": "8 pads posés\n", "error": null }
```

- `output` : ce que le script a imprimé (`print`) — son compte rendu.
- `error` : `null` si tout s'est bien passé, sinon `"ValueError (ligne 5) : pas de projecteur"`,
  la ligne étant celle **du script**, pas celle du noyau.

Une macro fautive répond **200 avec `ok: false`**, pas une erreur HTTP : le script est écrit dans
l'interface, il échoue comme on se trompe. Seule une macro introuvable est un **404**.

Une macro n'est **pas une transaction** : ce qui a été commité avant l'erreur reste en base.

À la fin d'une exécution — réussie ou non, puisque ce qui est commité l'est —, les vues que la
macro a modifiées sont annoncées sur le WebSocket : `{"type": "view_reload", "view_ids": [...]}`.
Le Player relit sa structure, l'éditeur propose de recharger. Rien n'est envoyé si la macro n'a
touché aucune vue.

---

## Vérification avant spectacle

### GET /api/verification/{project_id}
Pack `verification`. Ce qui empêcherait de jouer ce projet. Lit seulement : rien n'est déclenché ni envoyé.

```json
{
  "problemes": [{ "texte": "Lecture audio : le fichier « orage.wav » est introuvable", "lieu": "Vue « Régie » → Orage (#2)", "lien": "/widgets/2/blocks" }],
  "non_verifiables": [{ "texte": "Univers DMX Art-Net", "lieu": "Périphériques → Face", "lien": "/devices" }],
  "verifies": ["Vues : 1, blocs regardés : 4", "Fichiers présents : 1"]
}
```

`lien` : la page qui corrige, vide s'il n'y en a pas. `non_verifiables` : les périphériques qui ne visent pas un
port de l'ordinateur. **404** si le projet n'existe pas.

---

## Chronomètre de représentation

Pack `base`. Un chronomètre par projet, désigné par n'importe laquelle de ses vues. Il survit à un
redémarrage.

### GET /api/chronometre/{view_id}
**200** : `{ "en_marche": bool, "secondes": float }`. `secondes` est la durée écoulée au moment de la réponse.
**404** si la vue n'existe pas.

### POST /api/chronometre/{view_id}/{action}
`action` : `start` (démarre ou reprend), `stop`, `reset`. **200** : le nouvel état, même forme. Demander ce qui est
déjà le cas ne change rien, et `reset` est ignoré tant que le chronomètre tourne. **422** pour une autre action.
**507** si l'état n'a pas pu être écrit à côté de la base : il est appliqué quand même, jusqu'au prochain
redémarrage.

---

## Signaux

Pack `signaux`. Un poste est désigné par son projet et son nom, sans tenir compte des majuscules ni des espaces
autour. Rien n'est gardé au redémarrage. Les ordres passent par le WebSocket, donc aussi spectacle verrouillé.

### GET /api/signaux/postes
Les postes de tous les projets, un par nom. **200** : `[{ "projet_id": int, "projet": str, "nom": str }]`.

### GET /api/signaux/reseau?port={port}
L'adresse à donner à un téléphone quand la page est ouverte en `localhost`. **200** : `{ "ip": str | null, "port": int | null }`.
`ip` : l'adresse de l'ordinateur sur le réseau, `null` s'il n'est relié à aucun. `port` : le premier qui répond à cette
adresse, entre celui de la requête (facultatif) et celui du serveur ; `null` si aucun ne répond.

### WebSocket /ws/signaux/regie?vue={id}&poste={nom}
Le poste `nom` du projet de cette vue ; fermé si la vue n'existe pas. L'état entier part à la connexion, à chaque
changement et toutes les secondes :
`{ "t": secondes, "signal": "repos" | "prepare" | "top", "geste": str, "depuis": secondes, "telephones": int, "recus": int, "prets": int }`.
`t` est l'heure du serveur, sur sa propre horloge. `geste` identifie l'envoi. `telephones` : ceux dont l'écran est
visible et qui répondent encore ; parmi eux, `recus` affichent ce geste et `prets` y ont répondu.

Pour envoyer : `{ "signal": "repos" | "prepare" | "top", "geste": str, "t": secondes }`. `geste` est un identifiant
neuf, choisi par l'appelant, de 40 caractères au plus : l'envoi est pris quand l'état le renvoie. `t` est l'heure du
serveur au moment de l'appui ; un ordre vieux de plus de trois secondes est ignoré. Un message illisible aussi.

### WebSocket /ws/signaux/telephone?projet={id}&poste={nom}&tel={identifiant}
Même rythme : `{ "t", "signal", "geste", "depuis", "pret": bool, "existe": bool, "ecrans": bool, "presents", "moi", "autres" }`. `pret` : ce téléphone a répondu à
ce geste. `existe` à `false` : aucun widget *Signal* ne porte ce nom dans ce projet. `tel`, de 40 caractères au plus,
est choisi par le téléphone et reste le même après un rechargement.

`presents`, `moi` et `autres` ont la forme de `/ws/signaux/messages`, plus bas. `autres` : les messages des widgets des autres
postes, le plus ancien d'abord. `moi` : le « Problème » des téléphones de ce poste, qu'ils partagent. `presents` : les widgets
*Messages* ouverts. `ecrans` à `false` : le projet n'a aucun widget *Messages* avec un nom.

Le téléphone répond à chaque message, et à chaque changement de son côté, par
`{ "visible": bool, "geste": str, "pret": str, "affiche": [geste], "vu": [geste], "t": secondes }` : le geste affiché, celui
auquel il a répondu, les messages à l'écran et ceux qu'on a touchés. `pret` n'est compté que pour le « Prépare-toi » en cours.
Sans `affiche`, le téléphone ne compte que pour les signaux. Avec un `t` vieux de plus de trois secondes, la réponse est ignorée.
Muet plus de quatre secondes, il n'est plus compté.

Pour envoyer « Problème » : `{ "message": "probleme", "geste", "t" }`. Pour le retirer : `{ "message": "", "geste", "t", "vise" }`,
où `vise` est le geste du « Problème » en place ; s'il a été remplacé entre-temps, rien n'est retiré.

### WebSocket /ws/signaux/messages?vue={id}&poste={nom}
Les messages entre les postes d'un projet (widget *Messages*) ; fermé si la vue n'existe pas. Même rythme :
`{ "t", "presents": [nom], "moi": { "message", "geste", "depuis", "affiche": [nom], "vus": [nom] } | null, "autres": [{ "de": nom, "message", "geste", "depuis", "vu": bool }] }`.
`message` vaut `"pret"`, `"attends"`, `"probleme"`, `"retard"`, ou `""` dans `moi` s'il a été retiré. `presents` : les autres
postes, téléphones compris, dont l'écran est visible et qui répondent encore. `moi` : le dernier message de ce poste, ceux qui l'affichent et
ceux qui l'ont vu, avec `"Plateau (1 sur 2)"` si une partie seulement des écrans du poste l'a fait ; `null` si rien n'a été envoyé
depuis le démarrage. `autres` : le message en place de chaque autre
poste, et si celui-ci l'a vu ; le « Problème » d'un téléphone vient en plus, avec `"de": "Plateau (téléphone)"`. Le message d'un poste dont le widget n'existe plus n'est pas donné.

Pour envoyer : `{ "message", "geste", "t" }`, avec les règles des signaux pour `geste` et `t` ; `"message": ""` retire.
L'écran répond à chaque état, et à chaque changement de son côté, par
`{ "visible": bool, "affiche": [geste], "vu": [geste] }` : les gestes à l'écran, et ceux qu'on a touchés. Muet plus de
quatre secondes, il n'est plus compté.

---

## Verrou de spectacle

Pack `verrou`. Tant que le verrou est mis, toute requête qui modifie (`POST`, `PUT`, `PATCH`, `DELETE`)
reçoit **423** : `{ "detail": "Spectacle verrouillé : …" }`. Passent quand même : les lectures ; les `POST`
dont l'adresse finit par `trigger`, `play`, `pause`, `resume`, `stop` ou `seek` ; ce qui est envoyé par une
page `/player/…` (en-tête `Referer`) ; et `PUT /api/verrou`. Le WebSocket n'est pas concerné.

### GET /api/verrou
**200** : `{ "verrouille": bool }`. Un seul état pour tous les projets, gardé au redémarrage.

### PUT /api/verrou
**Corps** : `{ "verrouille": bool }`. **200** : le nouvel état. **507** si l'état n'a pas pu être écrit à côté
de la base : il est appliqué quand même, jusqu'au prochain redémarrage.

---

## Divers

### GET /api/health
Healthcheck. **Réponse 200** : `{ "status": "ok" }`.

### GET /player/{view_id}/manifest.json
Manifeste d'installation du Player de la vue `view_id` (app sur l'écran d'accueil d'un téléphone).
Le même que `/manifest.json`, mais `id` et `start_url` valent `/player/{view_id}` : le raccourci
ouvre ce Player, pas l'accueil. **Réponse 200** (`application/manifest+json`). Ne vérifie pas que
la vue existe.

### GET /{chemin}
Toute autre URL hors `/api` : un fichier de l'interface compilée (`frontend/build/`) s'il existe,
sinon `index.html` — recharger `/player/3` ou `/p/…` rouvre la bonne page. Absente si l'interface
n'a pas été compilée.
