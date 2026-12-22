# Pack `simu` — Simulateur lumière

Une page qui montre en 3D le spectacle d'un projet padloom2 : un petit plateau, des personnages, du
décor, des projecteurs et des guirlandes guinguette, mémoire par mémoire. Elle sert à proposer
une lumière en images à un metteur en scène, puis à lui montrer en direct ce que padloom2
envoie.

## Ce qu'il apporte

| | |
|---|---|
| Pages | `/p/simu` (menu *Construire → Simulateur*) ; `/p/salles` (menu *Déclarer → Salles*) ; `/p/simu/direct` (la page Direct, ouverte par **Direct ↗**, sans entrée de menu) |
| Routes | `/api/simu/*` : import, exemple, le spectacle de chaque projet, ses versions, ses rendus et ses objets 3D ; `/ws/simu`, le direct (`docs/api.md`) |
| Écoutes | Art-Net (UDP 6454) et OSC (UDP 9001), sur `127.0.0.1` seulement ; réglables par `SIMU_ARTNET_PORT` et `SIMU_OSC_PORT` (`0` coupe l'écoute) |
| Types d'objets | `simu_show` (le spectacle), `simu_version` (une version gardée), `simu_render` (une image ou un PDF envoyé), `simu_modele` (un objet 3D importé) — rangés dans le projet, sans page à eux ; `simu_salle` (une fiche de salle) — hors projet, commune à tous |
| Blocs, widgets, périphériques | aucun |
| Ce qu'il emprunte | les projecteurs du projet (`fixture`), ses mémoires (`scene`) et ses univers DMX, lus et écrits comme par n'importe quelle page ; sans le pack `dmx`, la liaison ne se fait pas et la page le signale |

**Supprimer `packs/simu/` le retire proprement** : la page et ses routes disparaissent, le reste
de padloom2 démarre comme avant. Les spectacles déjà enregistrés restent dans leurs projets,
sans page pour les ouvrir, et partent toujours avec l'export du projet.

## Ce que fait la page

On y conçoit une lumière : placer les personnages et le décor, accrocher et viser les
projecteurs (sur le plan de feu ou en 3D), régler les guirlandes ampoule par ampoule, composer
des mémoires et leurs variantes, puis sortir des images ou un PDF pour le metteur en scène. Le
détail des gestes est dans le guide (*Le simulateur lumière*).

- **Un éditeur comme celui des vues** : une barre (**← Construire**, **Plan | Vue 3D**, menu
  **Salle**, **Annuler**, **Rétablir**, **Versions**, **Exporter…**, **Direct ↗**), la palette
  **Éléments** à gauche (*Lumière*, *Plateau*, *Déjà dans le projet* ; un clic ajoute, le glisser sur le plan pose
  l'élément au point lâché ; lâché sur la Vue 3D, il prend sa place de départ), le plan
  ou la Vue 3D au centre avec la rangée **Mémoires** dessous, l'**inspecteur** à droite, qui
  n'apparaît que quand quelque chose est choisi.
- L'inspecteur d'un projecteur, d'une guirlande ou d'un élément donne en haut ce qui vaut pour
  tout le spectacle (nom, univers, adresse, gélatine, ouverture, accroche, visée…), puis, sous
  **Dans** *mémoire*, ce qui change d'une mémoire à l'autre (niveau, couleur LED, ampoules,
  place et posture). Toucher une mémoire ouvre sa fiche : nom, intention, fondu, exposition,
  variantes, niveaux, image de référence, **Comparer…**, **Dupliquer** (une copie complète,
  rangée juste après).
- **+ Nouvelle** part **vide** : tout à 0 (guirlandes comprises), aucun personnage ni décor
  posé. Ceux du spectacle qui ne sont pas posés dans la mémoire choisie sont dans la palette,
  sous *Personnages et décor* : glissés sur le plan, ils se posent au point lâché ;
  touchés, à leur dernière place dans cette mémoire. *Retirer de cette mémoire* (inspecteur)
  les y renvoie, sans les retirer du spectacle.
- **Lumières**, sur le plan et sur la Vue 3D : deux listes indépendantes, qui ne changent que
  l'affichage. Sur le plan, une lumière décochée n'est plus dessinée (ni symbole, ni faisceau,
  ni numéro) ; la liste est gardée par le navigateur, par projet, jamais dans le fichier. En Vue
  3D, une lumière décochée s'éteint à l'image jusqu'à **Tout rallumer** ou au rechargement ;
  les mémoires, la console et les exports n'en savent rien.
- **Une seule règle pour choisir**, sur la Vue 3D comme sur le plan : toucher un objet le
  choisit et ouvre l'inspecteur ; sous le pointeur, le plus proche gagne, le personnage à
  égalité en Vue 3D, le projecteur sur le plan ; re-cliquer au même endroit prend l'objet
  suivant dessous. Glisser un objet le déplace — accroche, visée, guirlande, personnage ou décor
  (dont la place est propre à la mémoire) — sur le plan. En Vue 3D, glisser un projecteur le
  vise ; partir d'ailleurs, personnages et décor compris, tourne la caméra, et l'on déplace
  par l'inspecteur. Sur le
  plan, glisser le vide le déplace ; molette, pincement ou **− +** zooment ; **Tout voir**
  recadre. Le plan montre une pastille par ampoule de guirlande ; la guirlande choisie y a deux
  ronds, un par bout, qu'on glisse séparément pour l'allonger ou la raccourcir.
- **Importer un objet 3D…**, dans la palette, ajoute un personnage, un meuble ou un décor à partir
  d'un fichier `.glb` (voir *Les objets importés*, plus bas).
- Le **×** de la mémoire choisie, dans la rangée, la supprime avec ses variantes (il en reste
  toujours au moins une).
- Tout s'enregistre tout seul, dans le projet ouvert ; **Annuler** / **Rétablir** (⌘Z,
  ⇧⌘Z) reviennent geste par geste.
- On passe d'une mémoire à l'autre **sans fondu** : le fondu est gardé dans le fichier pour la
  conduite, pas joué à l'écran.
- Les images exportées suivent le point de vue choisi à la dernière étape d'**Exporter…**, qui
  devient le **cadrage enregistré** (`cam`) : 1920 × 1080, avec le nom de la mémoire, son intention et la mention « Image
  d'intention ».
- Chaque projecteur **est** un projecteur du projet (*Déclarer → Projecteurs*) : nom, univers et
  adresse sont les mêmes des deux côtés, relus toutes les deux secondes. En créer un ici le crée
  dans le projet ; un PC, un PAR 64 ou une découpe y a un canal `dimmer`, un PAR LED `red`, `green`,
  `blue` (trois canaux, sans intensité). Des canaux réglés dans le projet (un autre mode DMX) ne sont jamais
  réécrits. Supprimer un projecteur ici ne le retire pas du projet ; il revient dans la palette,
  sous *Déjà dans le projet*.
- Un projecteur que le projet n'a pas (ou plus) est *hors patch* : il garde sa place et sa
  dernière adresse, **Mettre au patch** (dans l'inspecteur) le recrée. Sans univers DMX dans le
  projet, tout ce qu'on pose est hors patch ; une fois un univers déclaré, **Tout mettre au
  patch**, au bas de la palette, les ajoute tous.
- Chaque guirlande **est** aussi un projecteur du projet, de catégorie *Guirlande* : trois canaux
  par ampoule, `red_1`, `green_1`, `blue_1`, `red_2`… jusqu'à `blue_16` pour 16 ampoules (48
  canaux). Elle se règle à la console entière ou ampoule par ampoule. La créer ici la crée au
  premier canal libre ; changer son nombre d'ampoules réécrit ses canaux à la même adresse ; la
  mettre au patch la garde à son adresse si ces canaux sont libres, sinon au premier canal libre.
  Chaque ampoule a sa couleur dans chaque mémoire (rouge, vert, bleu en pixel).
- Deux appareils sur le même circuit DMX portent chacun une pastille rouge, sur le plan et à
  côté de leur adresse dans l'inspecteur (le survol nomme l'autre).
- Parmi les variantes d'une mémoire, une seule est **gardée** (★, celle qui se jouera) ; les
  autres sont en **brouillon**, conservées mais jamais jouées.
- Chaque mémoire du simulateur **est** une mémoire du projet, du même nom : ses niveaux et les
  couleurs des PAR LED sont ceux de la mémoire, relus toutes les deux secondes. Une retouche à la
  console (*Enregistrer dans une mémoire*) change l'image ; un niveau changé ici change la
  mémoire. Garder une autre variante lui passe la mémoire. Les ampoules des guirlandes au patch
  y sont, couleur × niveau sur leurs trois canaux. Les brouillons n'y sont pas. Le détail est
  dans le guide (*Les mémoires du simulateur sont celles du projet*).
- Chaque mémoire garde son **intention** et une **image de référence**, pour être refaite dans
  une autre salle.
- **Comparer…**, dans la fiche d'une mémoire : deux mémoires (ou une mémoire et son image de
  référence) côte à côte ; *Afficher celle-ci* y revient en Vue 3D.
- **Exporter…** est un assistant en trois étapes : quoi (dossier PDF, images, le spectacle en
  `.json`, niveaux DMX), quelles mémoires (les brouillons décochés ; sautée pour le spectacle),
  point de vue (*Salle*, *Côté jardin*, *Plongée*, *Cadrage actuel*, avec un aperçu ; sauté
  pour le spectacle et les niveaux DMX). Le point de vue choisi devient le cadrage enregistré
  du spectacle (`cam`), que suivent aussi les images de référence.
- **Versions** ouvre la liste des versions : garder, renommer, revenir, et **Importer un
  spectacle…**.
- Les **salles** sont des fiches communes à tous les spectacles (plateau, accroche, adresses),
  déclarées dans *Déclarer → Salles* (Ajouter part du spectacle en cours, Modifier change le nom
  et le plateau ou reprend l'accroche du spectacle, Supprimer). Le menu **Salle** de la barre
  en pose une ; *Salle → Plateau…* règle le plateau. Le détail est plus bas (*Les salles*).

## Le direct

Le simulateur reçoit ce que padloom2 envoie aux projecteurs **comme un boîtier Art-Net de
plus** : il suffit d'ajouter `127.0.0.1` aux hôtes de l'univers Art-Net (fiche du pack `dmx`).
Il n'envoie jamais rien, ni Art-Net ni DMX : il ne peut pas allumer un vrai projecteur.

| | |
|---|---|
| Art-Net, UDP 6454 | les 512 canaux de chaque univers ; convertis en niveaux par les projecteurs du projet (univers, adresse, canaux), comme les mémoires — un PAR LED sans `dimmer` prend son niveau dans ses couleurs |
| OSC, UDP 9001 | `/simu/tableau 2` ou `/simu/tableau Nuit` : la mémoire dont viennent personnages et décor sur la page Direct (l'éditeur ne change pas). Les autres adresses `/simu/…` sont ignorées, les autres messages aussi |
| Vers la page | seul le dernier état part, au plus 40 fois par seconde et seulement s'il a changé : une page lente saute des états, elle ne prend jamais de retard. Les pages des Players n'en reçoivent rien |
| Signal perdu | plus aucune trame depuis 1,5 s. padloom2 renvoie chaque univers toutes les secondes, même au repos : le silence est donc une vraie perte. L'image garde le dernier état |

**La page Direct** (`/p/simu/direct`, ouverte par **Direct ↗**, sans entrée de menu) montre
la Vue 3D du spectacle du projet choisi, au point de vue enregistré (`cam`), plein écran, avec
pour seuls repères une rangée discrète des mémoires gardées en bas et un point de signal. Avant toute trame : le dernier état gardé par le serveur, sinon la mémoire
choisie dans le simulateur sur ce poste, sinon le noir. Elle suit les trames dès qu'elles
arrivent (lumières seulement : personnages et décor viennent de la mémoire touchée dans la
rangée du bas, ou de `/simu/tableau` en OSC), garde le dernier état quand elles cessent, se reconnecte seule (toutes les secondes)
quand le serveur ne répond pas, et relit le spectacle et le patch toutes les deux secondes.
Elle n'écrit rien. Le point, en bas à gauche : vert si le signal est là, gris sinon. Double-clic
ou **F** : plein écran du navigateur.

Dans le simulateur, **Enregistrer ce qui joue** (rangée des mémoires, visible seulement quand
le signal est là) fait des niveaux reçus une mémoire neuve.

Les deux écoutes ne répondent qu'à la machine elle-même (`127.0.0.1`). Un port déjà pris
coupe cette écoute (le journal du serveur le dit) sans empêcher padloom2 de démarrer. Deux
serveurs padloom2 sur la même machine ne peuvent pas écouter tous deux 6454 : donne à l'un
d'eux d'autres ports (`SIMU_ARTNET_PORT`, `SIMU_OSC_PORT`).

Les guirlandes au patch suivent le direct comme les projecteurs : chaque ampoule prend ses
trois canaux reçus.

**Délai mesuré** : sur un Mac mini M1, dans Chrome, entre l'envoi d'une trame Art-Net et le
niveau dans l'image, 23 ms en médiane, 44 ms au pire, sur cent trames à 20 par seconde (la
cadence d'un fondu de padloom2), sans réseau.

## Un projet, un spectacle

Chaque projet padloom2 a **un** spectacle : la page ouvre celui du projet choisi dans la barre
du haut. Il est créé à la première ouverture, vide, sous le nom du projet : un plateau nu et une
mémoire.

Tout ce que le simulateur garde est un objet du projet :

| Sorte | Combien | Ce qu'il contient |
|---|---|---|
| `simu_show` | un par projet | l'état courant du spectacle (le fichier décrit plus bas) |
| `simu_version` | une par version gardée | sa date (`20261219-145717`, son identifiant), son nom, une copie du spectacle |
| `simu_render` | une par image ou PDF envoyé | le nom du fichier, la version d'où il vient, le fichier lui-même ; pour une image de référence, la mémoire dont c'est la référence |
| `simu_modele` | une par objet 3D importé | son nom, le fichier `.glb` lui-même et son empreinte (`hash`, le SHA-256 de son contenu) ; le même fichier importé deux fois n'est gardé qu'une fois |

| | |
|---|---|
| Exporter le projet | emporte le spectacle, toutes ses versions, toutes ses images et ses objets importés, dans le même fichier |
| L'importer ailleurs | rouvre le simulateur à l'identique, sous le nouveau projet |
| Renommer une version | change son nom, pas sa date : ses images restent avec elle, et le nom part avec l'export |
| Revenir à une version | l'état d'avant est d'abord gardé en version (« avant retour à … ») |
| Importer un fichier `.json` | remplace le spectacle, gardé d'abord en version (« avant import ») |
| Un export d'image | se range avec la dernière version si rien n'a changé depuis, sinon avec une version « envoi » créée pour lui |

Les images voyagent dans le fichier d'export du projet : chaque PDF ou image envoyé l'alourdit
d'autant (une image 1920 × 1080 pèse 2 à 3 Mo). Un objet importé aussi : son fichier reste dans le projet
même si l'élément est supprimé, car une version ou **Annuler** peut encore le demander.

L'image se calcule par étapes : elle est d'abord un peu granuleuse, puis s'adoucit en une
seconde environ, et **le calcul s'arrête** une fois l'image stable. Si l'image ralentit, sa
définition baisse d'elle-même plutôt que sa fluidité.

Il faut un navigateur qui sache faire de la 3D (WebGL 2) : un Chrome, un Safari ou un Firefox
récents. Sinon la page le dit.

## Les objets importés

Un fichier `.glb` est un objet 3D enregistré par un logiciel de dessin 3D ou téléchargé d'une
bibliothèque de modèles (glTF 2.0, version « tout en un fichier »).

| | |
|---|---|
| Ce qui est lu | la forme, et les couleurs unies des matières : quatre au plus par objet, les plus étendues ; les autres prennent la plus proche |
| Ce qui est ignoré | les images collées sur l'objet (textures), la transparence, les animations. Un objet dont l'aspect vient d'une image arrive en gris, et la palette le dit ; un personnage animé est pris dans sa pose de départ |
| À l'arrivée | centré, posé au sol, à la taille écrite dans le fichier (un `.glb` compte en mètres). Si sa plus grande dimension fait moins de 5 cm ou plus de 20 m, elle est ramenée à 1,7 m, et la palette le dit |
| Se règle ensuite | nom, une ou deux couleurs (les deux plus étendues), **Taille** (la plus grande dimension, de 5 cm à 20 m), **Basculer** et **Pencher** (un quart de tour vers l'avant ou sur le côté, pour redresser un objet couché) ; place et orientation par mémoire, comme tout élément |
| Refusé, avec la raison | un fichier abîmé ou d'un autre format, plus de 10 Mo, plus de 200 000 triangles, aucune forme, une forme compressée (Draco, Meshopt) ou rangée dans un autre fichier. Rien n'est alors enregistré |

L'objet reçoit la lumière et porte une ombre comme les autres éléments. Sur le plan, c'est un
carré de taille fixe, comme un praticable.

Le nombre de triangles pèse peu sur la fluidité : sur un Mac mini M1, une image de 1440 × 810 avec
dix projecteurs allumés se calcule en 18 ms sans objet importé, en 21 ms avec huit objets de
92 000 triangles.

## Les salles

Une **salle** est une fiche rangée hors de tout projet (`simu_salle`) : plateau (`W`, `D`, `H`,
`sol`, `fond`), accroche (`fx`, comme dans le spectacle mais sans `fixture_id`), et les rôles
DMX de chaque projecteur (`roles`, par `id`) quand il était au patch, et les guirlandes (`gu`,
sans `fixture_id`). Le brouillard, le décor, les personnages et le cadrage restent au spectacle.
Une fiche sans `gu` (enregistrée avant) laisse au spectacle les guirlandes qu'il a.

| | |
|---|---|
| Ajouter une fiche | *Déclarer → Salles → + Ajouter* : copie du plateau et de l'accroche du spectacle du projet en cours (sans projet : une salle vide) |
| Modifier une fiche | nom, dimensions, sol, fond ; *Reprendre l'accroche du spectacle* remplace `fx`, `gu` et `roles` par ceux du spectacle en cours |
| Poser une salle | copie, sans lien vivant : modifier l'un ne change pas l'autre |
| Avant de poser | l'image de chaque mémoire gardée devient sa référence (l'image de la salle précédente) ; le spectacle est gardé en version « avant salle … » |
| Un projecteur du même nom | reste le même projecteur du projet, à sa nouvelle adresse, et garde ses niveaux dans chaque mémoire (et sa couleur s'il reste un PAR LED) ; de même pour une guirlande, ampoule par ampoule |
| Un projecteur neuf | entre au patch sur le premier univers DMX du projet, éteint dans toutes les mémoires |
| Un projecteur que la salle n'a pas | retiré du projet |
| Les mémoires | réécrites sur la nouvelle accroche : canaux de l'ancienne retirés, nouveaux canaux aux niveaux réglés, canaux étrangers au simulateur gardés |
| Exporter un projet | n'emporte pas les fiches de salle (le spectacle garde sa copie) |

Le spectacle note la dernière salle posée (`salle`).

## Le fichier d'un projet

Un projet est un seul fichier JSON. Les noms de champs sont courts :

| Champ | Contenu |
|---|---|
| `v` | numéro de version du format (aujourd'hui `2`) |
| `nom` | nom du projet |
| `salle` | la dernière salle posée (facultatif) |
| `W`, `D`, `H` | ouverture, profondeur et hauteur du plateau, en mètres |
| `sol`, `fond`, `haze` | sol (`bois`, `noir`, `gris`), fond (`velours`, `toile`, `cyclo`), brouillard en % |
| `cam` | cadrage des images : angle (`az`), hauteur de vue (`el`), distance (`d`), hauteur visée (`ty`) |
| `fx` | projecteurs : type (`pc`, `par`, `dec`, `led`), accroche `x y z`, visée `tx ty tz`, ouverture `a` en degrés, gélatine Lee `g`, adresse DMX `ad`, netteté `net`, couteaux `c`, rotation `rot`, projecteur du projet `fixture_id` (absent : hors patch ; présent, `ad` n'est que le reflet de son adresse) |
| `gu` | guirlandes : deux points d'accroche, flèche `fl`, nombre d'ampoules `nb`, couleur de chaque ampoule quand la mémoire n'en donne pas `c`, première adresse `ad`, projecteur du projet `fixture_id` (comme pour `fx`). L'ancien champ `rgb` est encore lu, sans effet : toute guirlande est en R, V, B par ampoule |
| `it` | personnages et décor : type (`perso`, `table`, `chaise`, `cube`, `rhino`, `modele`), nom, couleurs, taille `s` ; pour un objet importé (`modele`), l'empreinte de son fichier `m` et ses quarts de tour `rx` (vers l'avant) et `rz` (sur le côté), de 0 à 3 |
| `modeles` | seulement dans le fichier sorti par **Exporter… → Le spectacle** : les objets importés, `{empreinte: {nom, b64}}` ; à l'import, ils sont rangés dans le projet et ce champ disparaît |
| `cues` | les mémoires (voir ci-dessous ; le champ garde ce nom) |

L'accroche, la visée et la gélatine sont communes à toutes les mémoires, comme au montage. Une
**mémoire** (`cues`) porte ce qui change : niveaux des projecteurs en % (`lv`), couleurs des PAR
LED (`co`), niveau et couleur de chaque ampoule (`g`), place et posture de chaque élément (`pl` ; `on: 0` :
pas posé dans cette mémoire, sa dernière place gardée), plus son
nom (`n`), sa variante (`v`), sa marque de brouillon (`br: true`, absente sur la variante gardée), son intention (`txt`), son fondu en secondes (`fd`, gardé dans le fichier mais pas joué à l'écran) et son
exposition (`ev`). Une variante gardée porte aussi sa mémoire du projet (`scene_id`) : pour ses
projecteurs au patch, `lv` et `co` ne sont alors que le reflet de la mémoire. `sm: true` marque
une mémoire supprimée dans padloom2 (il n'en reçoit pas d'autre d'office). L'exposition change seulement l'image, jamais un niveau.

Chaque mémoire a un **identifiant** (`id`) qui ne change pas quand on la renomme ou la déplace.
Une **variante** pointe vers sa mémoire d'origine par `de`. Parmi une mémoire et ses variantes,
un seul n'a pas `br` : c'est la variante gardée. À l'ouverture, un fichier qui n'en a aucune ou
plusieurs est remis d'aplomb (la première gardée trouvée, sinon la première de la mémoire) ; un
fichier écrit avant `br` garde donc la première variante de chaque mémoire.

Les fichiers enregistrés par le premier simulateur (une page seule, `v: 1`) s'importent tels
quels : chaque mémoire reçoit un identifiant, et une mémoire qui porte le nom d'une mémoire
précédente devient sa variante.

## L'image témoin

Les images des deux mémoires de l'exemple sont gardées dans `packs/simu/engine/temoin/`. Après
toute modification du moteur de rendu, on recalcule les deux images et on les compare :

```bash
node packs/simu/engine/temoin/verifier.mjs http://localhost:5173/p/simu
```

Il faut le serveur de développement lancé, Google Chrome, et le paquet `playwright-core`. Le
script photographie toujours le projet d'exemple, quel que soit le spectacle ouvert. Le
résultat dit, pour chaque mémoire, « identique » ou « DIFFÉRENT ». Le rendu dépend de la carte
graphique : une image témoin vaut pour la machine qui l'a produite.

## Fluidité mesurée

Sur un Mac mini M1, dans Chrome, image de 1440 × 810 pixels, douze projecteurs et trente-deux
ampoules allumés pendant un fondu : **environ 55 images par seconde**, pour le premier simulateur
comme pour cette page.
