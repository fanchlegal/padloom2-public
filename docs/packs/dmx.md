# Pack `dmx` — Lumière

Deux `kind` de Device (Art-Net, USB), le patch de projecteurs, les mémoires, le mode console (sélection, Programmeur, aveugle), les submasters et les effets.

C'est le plus gros pack, et le test de la refonte : supprimer ce dossier laisse une application qui démarre et ne mentionne plus nulle part un projecteur.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (24) | `assign_scene`, `blind_apply`, `blind_discard`, `blind_enter`, `clear_touched`, `color_from_scene`, `correct_scene`, `dmx_channels`, `dmx_role_index`, `dmx_roles`, `effect_fixtures`, `effect_channels`, `effect_stop`, `grand_master`, `highlight`, `recall_scene`, `recall_scene_up_down`, `record_into_scene`, `record_scene`, `select_fixture`, `show_roles`, `show_selection`, `submaster`, `submaster_slot` |
| Widgets (3) | `beam`, `light`, `pool` |
| Pages | `/p/fixtures` (projecteurs), `/p/memoires` (mémoires), `/p/table` (table lumière) |
| Routes | `/api/dmx/ports`, `/api/dmx/devices/{id}/state`, `/api/dmx/patch-alerts`, `/api/dmx/in-place`, WebSocket `/ws/dmx/table/{id}` et `/ws/dmx/preview` (`docs/api.md`) |
| Types d'entité | `fixture`, `fixture_profile` (bibliothèque globale, `scoped=False`), `scene` |
| Kinds de Device | `dmx_artnet`, `dmx_usb` |
| État live | `live.pack.dmx` — `{ fixtures, state }` (`live.ts`) |
| Façade `pl` | `pl.dmx.send`, `pl.effects` |

Tout est dans `packs/dmx/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Art-Net** : le champ `host` d'un univers accepte plusieurs adresses séparées par des virgules
(`10.0.0.5, 127.0.0.1`) ; chacune reçoit le même paquet. Chaque univers déjà envoyé est renvoyé
toutes les secondes, même sans changement, tant que padloom2 tourne.

**Modèles de projecteur** : le champ « Modèle » de `/p/fixtures` propose les entités
`fixture_profile` de l'utilisateur (« Mes modèles ») et treize modèles livrés, du gradateur au PAR LED
six couleurs (« Livrés avec padloom2 »). Ces derniers sont dans `ui/stock-profiles.ts`, une ligne par
modèle, les rôles dans l'ordre des canaux. Ils ne sont pas des entités : l'API et
`/entities/fixture_profile` ne les montrent pas, et rien n'est écrit dans la base.

**Feuille d'accroche** : *Imprimer*, sur `/p/fixtures`, sort le patch du projet trié par périphérique
puis par adresse, avec les alertes d'adresse sous chaque projecteur concerné. Le tri est dans
`pages/fixtures/patch-sheet.ts`.

**Alertes d'adresse** : `patch.py` les calcule pour les projecteurs d'un projet, et rend des phrases prêtes à
afficher. `/p/fixtures`, la feuille d'accroche et *Vérifier avant le spectacle* montrent les mêmes.

| | `/p/fixtures` et feuille d'accroche | *Vérifier avant le spectacle* |
|---|---|---|
| Canaux en commun sur un même périphérique | à corriger | problème |
| Canaux au-delà de 512 | à corriger | problème |
| Même canal de base et mêmes rôles | indiqué, sans alerte | rangé sous *Vérifié* |

Un projecteur occupe tout, de son canal de base au plus grand décalage de rôle, trous compris ; sans rôle, son
canal de base. Ne sont pas comparés : deux projets, ni deux périphériques réglés sur le même univers Art-Net.

**Table lumière** : `/p/table` donne un fader par canal d'un périphérique et les 512 valeurs qui sortent, avec le
nom et le rôle des canaux patchés. Son mode d'emploi est dans le guide, *Essayer un canal*.

| | |
|---|---|
| En quittant la page | rien ne bouge ; la table retient ce qu'elle a changé jusqu'au redémarrage du serveur |
| *Rendre la lumière d'avant* | seulement les canaux que rien n'a repris depuis, sur le périphérique affiché |
| Canal pris pendant un fondu ou un effet | rendu à l'arrivée du fondu, ou à sa valeur d'avant l'effet |
| Général | s'applique ; la page montre la valeur du fader et celle qui sort |
| Mode aveugle, canaux touchés | ignorés, comme par *Régler des canaux DMX* |
| Plusieurs écrans | une seule table : tous voient les mêmes faders et peuvent rendre |

**Après un redémarrage** : la même page propose de remettre la lumière d'avant. Mode d'emploi dans le guide,
[Retrouver la lumière après un redémarrage](../user-guide.md#retrouver-la-lumière-après-un-redémarrage).

| | |
|---|---|
| Ce qui est noté | la valeur demandée de chaque canal, avant le général, et le niveau du général ; tous projets et tous périphériques |
| Canal en plein fondu, sous un effet | sa valeur d'arrivée ; sa valeur d'avant l'effet, ou celle de l'instant si l'effet garde ses valeurs à la fin |
| Où, quand | `lumiere.json`, à côté de la base : une fois par seconde si quelque chose a changé, sinon une fois par minute pour la date. Ni l'export ni les sauvegardes ne le contiennent |
| Au démarrage | rien n'est envoyé |
| Remettre | un envoi sans fondu des 512 canaux de chaque périphérique noté ; un périphérique absent de cette lumière garde ses canaux et suit le général |
| Gardées | les cinq dernières lumières, une par arrêt ; un noir complet n'est pas proposé |
| Fichier abîmé | rien n'est proposé, le journal le dit, et le fichier est remplacé au premier envoi |

**Le général laisse vivre ce qui bouge** : le monter ou le baisser n'arrête ni un fondu, ni un effet.

**Supprimer `packs/dmx/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).

## Historique et détail

> Déplacé depuis `CAHIER_DES_CHARGES.md` §6.6 le 23/09/2026 (DEC-77) : ceci documente une
> **famille de blocs**, pas le produit. Le noyau ne connaît ni projecteur ni scène.
>
> Les entités `fixture`, `fixture_profile` et `scene` sont déclarées par ce pack
> (`packs/dmx/entities.py`), pas par le noyau.

## Objectif et principes

Objectif : piloter un grand nombre de circuits (ex. 18 projecteurs RGB = 54 canaux) avec un petit contrôleur physique (ex. 8+1 faders), à la manière d'une console lumière classique — sans construire une console complète.

**Modes = Vues.** Il n'y a pas de nouvelle machine à états : "passer en mode Enregistrement" est un bloc `switch_view` qui change quelle Vue est actuellement bindée au contrôleur physique ayant déclenché l'événement. Les mêmes pads physiques changent donc de sens parce qu'on a changé de Vue — aucun nouveau concept de données, juste un bloc en plus (cf. `.dev/DECISIONS.md` DEC-06).

**Sélection, scopée à la vue Enregistrement.** Un pad configuré en `select_fixture` (mode remplace ou ajoute) définit quel(s) Fixture(s) sont "ciblés". Sélectionner plusieurs projecteurs permet une édition de groupe (le fader rouge bouge le rouge de tous les projecteurs sélectionnés en même temps).

**Faders dynamiques.** Dans cette même vue, un banc de faders est configuré en `dmx_output` **mode "sélection courante, rôle X"** (rouge/vert/bleu/dimmer...) plutôt qu'en mode "Device fixe" : à l'exécution, le bloc résout le ou les Fixtures actuellement sélectionnés et applique la valeur au canal correspondant à ce rôle, pour chacun. Chaque mouvement de fader écrit aussi en direct dans le Programmeur (retour visuel immédiat, comme sur une vraie console).

**Enregistrement partiel.** `record_scene` lit uniquement les canaux marqués "touchés" dans le Programmeur depuis le dernier enregistrement, crée une `Scene`, puis réinitialise les marqueurs "touché" (les valeurs DMX en sortie, elles, restent inchangées). Ça évite qu'une scène écrase par erreur des canaux que l'opérateur n'a pas réellement réglés.

**Rappel.** Dans la vue Lecture, un pad configuré en `recall_scene` référence une Scene existante (menu déroulant, même pattern que `play_sequence` dans padloom) et envoie ses `entries` telles quelles au déclenchement.

**Rappel à deux temps.** `recall_scene_up_down` rappelle une mémoire avec un temps pour les canaux qui montent
(`fade_up`) et un pour ceux qui descendent (`fade_down`), en secondes. `recall_scene` garde un seul temps pour tout.

| | |
|---|---|
| Monte ou descend | valeur de la mémoire comparée à celle demandée à l'appui, avant le général. Un canal en plein fondu, sous un effet ou tenu par la table lumière compte pour sa valeur à cet instant |
| Durée | le plus long des deux temps, quoi qu'il y ait à monter ou à descendre ; un temps à 0 fait sauter son côté |
| Canaux arrivés | restent tenus par le rappel jusqu'à la fin, comme dans un fondu simple |
| Repris en route | les autres canaux vont au bout, sur tous les périphériques ; tout repris, ou *Panic*, le flow s'arrête sans `success` |
| Plusieurs périphériques | ils fondent ensemble ; un périphérique supprimé est ignoré |
| Couleur, `pan`, `tilt`, `mode` | montent ou descendent comme des nombres |
| Mode aveugle | la mémoire est préparée, la lumière ne bouge pas, les deux temps ne servent pas |
| Mémoire supprimée | sortie `error`, message dans `ctx["recall_scene_error"]` |

**Grand master.** Un niveau général 0..1 appliqué en toute dernière étape, après tout le reste
(Programmeur, mémoires, submasters, effets) : le 9e fader d'un APC mini, pour tout baisser d'un
geste sans perdre ce qui était monté. Il retient ce qui a été *demandé* avant mise à l'échelle,
sinon remonter le fader ne rendrait rien — à 0, la sortie ne contient plus aucune information.
Seuls les canaux d'intensité sont mis à l'échelle, une lyre ne part pas en butée. `panic` le remet
à 100 %. Un fader relié directement au bloc, ou derrière une *Reprise douce d'un fader*, affiche ce niveau dès l'ouverture de sa vue, comme les faders
de submaster ([guide](../user-guide.md#les-submasters)). Détail et alternatives rejetées : `.dev/DECISIONS.md` DEC-90.

**Enregistrer dans un emplacement.** `record_scene` crée toujours une mémoire *de plus*, qu'aucun
pad ne rappelle : la boucle « enregistrer → rappeler » passait donc forcément par l'ordinateur.
`record_into_scene` écrase une mémoire **existante** en lui gardant son nom et son id, donc le pad
qui la rappelle continue de la rappeler. Il écrase, il ne fusionne pas : les canaux non touchés
disparaissent de la mémoire.

**Régler une mémoire à l'écran.** `/p/memoires` montre une mémoire projecteur par projecteur : intensité, couleur, et les
autres rôles repliés. Ouvrir puis enregistrer ne change aucune valeur : seuls les canaux du projecteur réglé sont écrits.
L'essai sur les projecteurs est rendu par le serveur dès que la page se ferme
([guide](../user-guide.md#régler-une-mémoire-à-lécran)).

**Corriger une mémoire.** `correct_scene` ne change dans une mémoire existante que les canaux retouchés, et
garde tous les autres. Un canal que la mémoire n'avait pas y est ajouté.

| | |
|---|---|
| Retouché | réglé par `dmx_roles` ou `dmx_role_index` depuis le dernier enregistrement, et encore à cette valeur : un canal repris par une mémoire, un autre envoi ou *Panic* ne compte plus |
| Valeur retenue | celle demandée, avant le général ; au terme du fondu si la retouche est en fondu |
| Effet, *Highlight* ou table lumière sur le canal | la retouche faite avant compte toujours, la valeur de l'effet ou de l'essai jamais. Un effet réglé pour garder ses valeurs à la fin, lui, annule la retouche |
| Mode aveugle | la mémoire change, pas la lumière ; les canaux chargés par un rappel ne sont pas des retouches |
| Après une correction | les canaux touchés sont oubliés, la lumière ne bouge pas |
| Rien de retouché, mémoire supprimée | sortie `error`, message dans `ctx["correct_scene_error"]` ; ni la mémoire ni les canaux touchés ne changent |

`color_from_scene` (« Couleur d'après une mémoire ») pose sur un pad la couleur que sa mémoire
produirait si on la rappelait — à l'écran **et** sur le contrôleur. La couleur est **enregistrée**
sur le widget, contrairement à `set_color` : c'est une donnée durable (elle dit ce que contient
l'emplacement), et c'est ce qui la fait survivre au changement de vue, le renvoi des LEDs relisant
`style.color`. Une mémoire enregistrée sur un Device où aucun projecteur n'est patché ne donne
aucune couleur — il n'y a rien pour l'interpréter.

**Choisir un rôle dans une liste.** *Régler des projecteurs* et *Effet sur des projecteurs* proposent les rôles
de tous les projecteurs du projet, même ceux qu'aucun projecteur choisi dans le bloc n'a. Un rôle déjà enregistré
y reste, même si plus aucun projecteur ne l'a. Ce champ s'appelle `dmx_role` ; un bloc à toi peut s'en servir.

**Des faders qui suivent le projecteur sélectionné.** Un fader réglé sur « rouge » ment dès qu'on
sélectionne un projecteur qui n'a pas ce rôle — un laser a pan, tilt, zoom. `dmx_role_index` règle
le **Nième** rôle de la sélection au lieu d'un rôle nommé, et `show_roles`, posé juste après une
sélection, écrit sur chaque fader le rôle qu'il règle vraiment et donne au pad du dessus la couleur
de ce rôle (rouge pour `red`, gris pour un canal de mode — mieux vaut pas de couleur qu'une couleur
trompeuse). L'ordre des rôles vient de `roles_ui.ordered_roles` : les couleurs d'abord, puis le
reste dans l'ordre du patch.

**Voir ce qui est sélectionné.** `show_selection` (« Éclairer les pads de sélection »), posé au
même endroit, rallume une rangée de pads d'après la sélection : pleine couleur pour les
sélectionnés, veilleuse pour les autres. Il **relit la sélection** au lieu d'allumer celui qu'on
vient de toucher, ce qui est la seule façon de rester juste en mode « bascule », où plusieurs pads
sont allumés à la fois et où chaque appui change l'état de toute la rangée.

Il ne demande pas quel pad sélectionne quoi : il lit le `select_fixture` posé derrière chaque pad
de la rangée. Un pad qui ne sélectionne rien n'est pas touché, un pad de groupe ne s'allume que si
tout son groupe est sélectionné. Chaque pad garde **sa** couleur en veilleuse plutôt que de virer
au gris : c'est ce qui dit encore de quel projecteur il s'agit. Attention au seuil du renvoi LED —
une veilleuse sous 25 % éteint le bouton du contrôleur tout en le laissant visible à l'écran, d'où
le défaut à 50 %.

**Donner une mémoire à un fader.** Un fader de `submaster` est cloué à la mémoire choisie quand on
pose la vue. `assign_scene` + `submaster_slot` renversent ça : le **fader** est fixe (« fader n° 3 »)
et la mémoire change, au gré du pad qu'on touche dans sa colonne. C'est l'assignation d'une console,
et c'est ce qui permet à 8 faders de couvrir 32 mémoires. La mémoire qu'un fader jouait est ramenée
à zéro quand on lui en donne une autre — sinon elle resterait mélangée en HTP alors que plus aucun
fader ne la tient. Deux briques plutôt qu'un champ qui choisirait entre mémoire fixe et mémoire
donnée (invariant 3) ; `submaster` reste pour un fader dédié à une mémoire.

Son champ « Luminosité » pose la même couleur en plus ou moins vif : c'est ainsi qu'une colonne
montre lequel de ses pads est en service, sans qu'aucun perde la couleur de sa mémoire — la
repeindre en blanc dirait « c'est celui-ci » mais plus « de quelle couleur il est ».

`clear_touched` (« Oublier les canaux touchés ») repart d'une feuille blanche avant un
enregistrement, **sans toucher à la lumière** : il efface les marqueurs, jamais les valeurs en
sortie. Sans lui, un réglage abandonné en cours de route se retrouvait dans la mémoire suivante.

Le geste de console complet (armer, puis appuyer sur la destination) se construit **sans brique
supplémentaire** : un bloc `script` pose l'état d'armement dans `ctx`
(`ctx['armed'] = bool(pl.state.get('rec_armed'))`), et `condition` l'y lit pour aiguiller entre
`record_into_scene` et `recall_scene`. Câblage complet dans la macro « Poser Live light et Show light (APC mini mk2) » (*Construire → Macros*).

Volontairement absent du MVP (cf. §2.2) : niveaux de playback/submaster, mode blind (prévisualiser sans envoyer en live). La durée de fondu d'un rappel de scène est, elle, livrée (DEC-53).


## Ce que la refonte v2 a changé (R4, fait)

- Sélection courante, Programmeur et mode Blind sont sortis de `backend/console_state.py` pour
  descendre dans `packs/dmx/state.py`, importé par les seuls blocs de ce pack. L'état on/off par
  widget, lui, est générique et vit dans `pl.state`.
- La couleur live d'une Fixture reflétée sur une LED physique n'est plus résolue par le noyau :
  ce pack pousse la couleur dans le puits LED (`register_led_sink`), que le pack `midi` a
  enregistré — aucun des deux n'importe l'autre (DEC-81).
- Depuis R4b, le widget `light`, la page `/p/fixtures` et la part `live.pack.dmx` vivent dans ce
  dossier avec le reste du pack (DEC-82).

- `dmx_output` et son commutateur `target` ont été scindés en **`dmx_channels`** (« Régler des
  canaux DMX ») et **`dmx_roles`** (« Régler des projecteurs ») ; `effect` en
  **`effect_fixtures`** et **`effect_channels`**. Un champ ne doit jamais changer ce qu'un bloc
  fait (invariant 3). Les flux enregistrés sont réécrits par la migration `e5b2d90c41af`, pas
  supprimés : la valeur de `target` dit vers quelle brique chaque nœud part.

**Reste à faire** : `blind` porte encore trois gestes dans une brique (entrer / appliquer /
annuler), cf. `DETTE-BLOC-ACTION-01`.
