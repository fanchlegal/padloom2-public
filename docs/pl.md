# Écrire du code dans padloom2 — la référence de `pl`

La plupart du temps, tu construis une surface de contrôle sans écrire une ligne de code : tu poses
des widgets dans une vue, et tu branches des blocs derrière chacun. Mais il arrive qu'un bloc
n'existe pas pour ce que tu veux faire, ou qu'une vue de 180 boutons soit trop longue à poser à la
main. C'est là qu'on écrit du Python, et c'est ce que cette page explique.

**Il n'y a qu'un seul objet à connaître : `pl`.** Il est déjà là quand ton code démarre, tu n'as
rien à importer. Tout passe par lui : lire une vue, allumer un bouton, attendre une seconde, poser
un widget, envoyer du DMX.

```python
await pl.widget("Master").color("#ff0000")     # ce bouton devient rouge
await pl.wait(1)                               # une seconde
await pl.panic()                               # tout s'arrête
```

Cette page suppose que tu sais lire du Python — une boucle, une condition, un dictionnaire. Elle
ne suppose rien d'autre : chaque notion de padloom2 y est expliquée avant d'être utilisée.

---

## Sommaire

1. [Les notions](#1-les-notions) — le vocabulaire, à lire une fois
2. [Où écrire du code](#2-où-écrire-du-code)
3. [Les règles qui valent partout](#3-les-règles-qui-valent-partout)
4. [`ctx` — ce que ton code sait du déclenchement](#4-ctx--ce-que-ton-code-sait-du-déclenchement)
5. [Lire la structure : vues et widgets](#5-lire-la-structure--vues-et-widgets)
6. [Lire les objets déclarés : entités, périphériques, blocs](#6-lire-les-objets-déclarés--entités-périphériques-blocs)
7. [Construire : créer des vues, des widgets, des flows](#7-construire--créer-des-vues-des-widgets-des-flows)
8. [Agir : attendre, déclencher, couper, appeler](#8-agir--attendre-déclencher-couper-appeler)
9. [Parler aux écrans : couleurs, valeurs, commandes](#9-parler-aux-écrans--couleurs-valeurs-commandes)
10. [Se souvenir de quelque chose : `pl.state`](#10-se-souvenir-de-quelque-chose--plstate)
11. [Ce que les packs ajoutent : son, lumière, MIDI, OSC](#11-ce-que-les-packs-ajoutent--son-lumière-midi-osc)
12. [Les macros](#12-les-macros)
13. [Quand ça se passe mal](#13-quand-ça-se-passe-mal)
14. [Recettes](#14-recettes)

---

## 1. Les notions

Le vocabulaire de padloom2, dans l'ordre où on le rencontre. Si tu connais déjà l'outil, tu peux
sauter à la §2 — mais les mots **kind**, **entité** et **flow** reviennent partout dans les pages
suivantes.

### Un projet

Tout ce qui concerne une installation : ses écrans, ses appareils, ses objets. Tu peux en avoir
plusieurs et basculer de l'un à l'autre depuis la barre du haut. Un spectacle, une salle de
réunion et un banc de test sont trois projets qui ne se voient pas entre eux.

Quand ton code crée quelque chose sans préciser où, c'est dans le projet courant que ça atterrit.

### Une vue

Un écran : une grille de boutons, de faders et d'afficheurs. C'est ce qu'on ouvre en plein écran
pour s'en servir en direct. Une installation a souvent plusieurs vues — « Lumière », « Son »,
« Réglages » — et un bouton peut faire passer de l'une à l'autre.

Une vue a un **nom**, et une grille : combien de colonnes, combien de lignes, la taille d'une case.

### Un widget

Un élément posé dans une vue : un bouton (`pad`), un fader (`slider`), un potentiomètre (`knob`),
une étiquette, une horloge, un afficheur de projecteur… La liste dépend de ce qui est installé
chez toi ; la palette de l'éditeur de vue te la montre.

Chaque widget a trois identités, et il faut bien les distinguer :

| | Exemple | À quoi ça sert |
|---|---|---|
| **son id** | `147` | son numéro unique dans toute l'installation |
| **son numéro** (`local_no`) | `3` | son rang dans SA vue : le 3e widget posé ici |
| **son libellé** | `"GO 1"` | le texte affiché dessus |

Dans ton code tu peux le désigner par n'importe lequel des trois. Le libellé est le plus lisible,
l'id le plus sûr.

Le **numéro** est attribué à la création et ne bouge plus jamais : si tu supprimes le widget n° 3,
personne ne récupère le 3. Deux vues différentes ont chacune leur n° 1.

### Le style et la position d'un widget

Deux choses distinctes, qu'on règle avec deux verbes différents :

- le **style**, c'est son apparence et ses réglages : son libellé, sa couleur, et ce dont ce
  widget-là a besoin. Chaque sorte de widget lit ce qui la concerne ;
- la **position**, c'est où il est dans la grille : sa colonne, sa ligne, et éventuellement sur
  combien de cases il s'étale.

```python
pad = pl.widget("GO 1")
pad.set(color="#ff0000")      # le style
pad.move(col=4, row=2)        # la position
```

### Un flow, des blocs, des sorties

Derrière chaque widget il y a un **flow** : le petit schéma qui dit ce qui se passe quand on
l'actionne. Tu le construis dans l'éditeur de blocs, en reliant des cases entre elles.

- un **bloc** est une case qui fait une chose : attendre, envoyer du DMX, jouer un son, tester une
  condition. Chaque bloc a un `kind` (son identifiant, ex. `"delay"`) et des **réglages** (pour
  `delay` : combien de secondes) ;
- une **sortie** est un point de départ sur le bord droit d'un bloc. La plupart des blocs n'en ont
  qu'une, appelée `default`, et la suite part de là. Un bloc « Condition » en a deux, `true` et
  `false` : ce qui est branché sur `true` ne s'exécute que si la condition est vraie ;
- le flow commence toujours par un bloc **Déclencheur**.

Deux branches partant de la même sortie s'exécutent **en même temps**, pas l'une après l'autre.
Deux attentes de 2 et 5 secondes branchées côte à côte durent 5 secondes en tout, pas 7.

### Un déclencheur

Ce qui met un flow en route. Il y en a de plusieurs sortes :

- un **appui** sur le widget, à l'écran ou depuis le Player ;
- un **pad physique** d'un contrôleur MIDI, qu'on associe au widget (c'est ce qu'on appelle une
  **liaison**) ;
- un **message OSC** reçu sur une adresse ;
- un **autre flow** qui appelle celui-ci.

Ton code peut savoir d'où vient le déclenchement, et réagir différemment — voir la [§4](#4-ctx--ce-que-ton-code-sait-du-déclenchement).

### Le Player

La vue ouverte en plein écran, celle dont on se sert pendant le spectacle. Plusieurs écrans
peuvent afficher la même vue en même temps.

Ton code peut **pousser** des choses vers eux : changer la couleur d'un bouton, bouger un fader,
afficher un décompte. Ces envois-là ne sont **pas enregistrés** : ils durent tant que la page est
ouverte, et au rechargement le widget reprend son apparence normale.

### Un périphérique

Un appareil ou une destination, décrit une fois dans *Déclarer → Périphériques* et réutilisé
partout ensuite : un univers DMX, un port MIDI, une cible OSC.

Un périphérique a un nom, un `kind` (voir juste en dessous) et sa configuration propre : une
adresse IP pour de l'Art-Net, un nom de port pour du MIDI.

### Une entité

Un objet que tu déclares une fois et que tu réutilises : un projecteur, une mémoire de lumière,
une séquence, un groupe audio. Ils sont rangés dans le menu *Déclarer*, et ce sont les **packs**
installés qui décident lesquels existent.

Une entité a toujours les mêmes quatre informations — un **id**, un **nom**, un **projet**, un
**kind** — plus ses champs à elle, qui dépendent de son kind. Une mémoire a une liste de valeurs
enregistrées ; un projecteur a une adresse de départ et des rôles de canaux.

Dans ton code, une entité revient **à plat** : un seul dictionnaire où ses champs propres sont
mélangés aux quatre autres.

```python
pl.entity("scene", "Noir")
# {'id': 42, 'name': 'Noir', 'kind': 'scene', 'project_id': 1, 'entries': [...]}
```

Les vues, les widgets et les périphériques ne passent **pas** par là : ils ont leurs propres
verbes (`pl.view`, `pl.widget`, `pl.device`).

### Un `kind`

Le mot que tu vas croiser partout. C'est toujours la même idée : **une étiquette qui dit de quelle
sorte est un objet**, écrite en minuscules, sans accent ni espace.

| Le kind de… | Dit… | Exemples |
|---|---|---|
| un **widget** | quelle sorte d'élément c'est | `"pad"`, `"slider"`, `"knob"`, `"light"` |
| un **périphérique** | à quoi on parle | `"midi"`, `"osc"`, `"dmx_artnet"`, `"dmx_usb"` |
| une **entité** | quelle sorte d'objet c'est | `"fixture"` (projecteur), `"scene"` (mémoire), `"sequence"` |
| un **bloc** | lequel c'est | `"delay"`, `"condition"`, `"recall_scene"` |
| une **liaison** | d'où vient le signal | `"midi"`, `"midi_release"` |

**Il n'existe nulle part une liste figée de kinds** : chaque pack installé ajoute les siens. Pour
savoir lesquels tu as :

| Pour voir les kinds de… | Regarde |
|---|---|
| widgets | la palette de l'éditeur de vue |
| périphériques | le menu déroulant de *Déclarer → Périphériques* |
| entités | les entrées du menu *Déclarer* |
| blocs | la *Bibliothèque de blocs*, ou `pl.blocks()` dans ton code |

Un kind est une simple chaîne de caractères : padloom2 ne vérifie pas que tu en as écrit un qui
existe. Une faute de frappe passe donc souvent sans rien dire — c'est la première chose à
soupçonner quand une lecture revient vide.

### Un pack

Un dossier qui apporte une famille de choses : le pack `dmx` apporte les projecteurs, les
mémoires, les blocs de lumière ; le pack `audio` apporte la lecture de son ; le pack `midi`
apporte les contrôleurs.

Ce qui t'intéresse pour écrire du code : **certains verbes n'existent que si le pack est
installé.** `pl.audio.play(...)` marche avec le pack `audio`, et disparaît si on le retire. Le
message d'erreur est alors explicite.

### Une macro

Un script Python gardé sous un nom, qu'on relance d'un clic depuis *Construire → Macros*. C'est
l'outil pour **poser une vue entière à ta place** au lieu de placer 180 boutons à la main. Tout le
détail est en [§12](#12-les-macros).

### `pl` et `ctx`

Les deux mots qui sont déjà définis quand ton code démarre :

- **`pl`** — tout ce que tu peux faire. C'est le sujet de cette page.
- **`ctx`** — ce que ton code sait de *ce* déclenchement : quel widget, quelle vue, avec quelle
  valeur. C'est un dictionnaire, expliqué en [§4](#4-ctx--ce-que-ton-code-sait-du-déclenchement).

---

## 2. Où écrire du code

Il y a quatre endroits, et le même `pl` est disponible dans les quatre.

### Le bloc « Script Python »

Dans l'éditeur de blocs d'un widget, pose un bloc **Script Python** et écris dedans. C'est le
moyen le plus direct : pas de fichier à créer, ça s'exécute quand le widget est actionné.

Pour un ajustement ponctuel sur un seul bouton.

### Un bloc à toi

*Construire → Bibliothèque de blocs → + Ajouter.* Tu écris un vrai bloc, avec son nom, ses
réglages et ses sorties ; il apparaît ensuite dans la palette et se réutilise sur autant de
widgets que tu veux.

Un fichier de bloc contient deux choses : une description `BLOCK` et une fonction `run`.

```python
BLOCK = {
    "kind": "seuil",                  # son identifiant, en minuscules
    "label": "Au-dessus du seuil ?",  # ce qui s'affiche dans la palette
    "category": "Logique",            # son rayon dans la palette
    "fields": [                       # les réglages proposés à l'utilisateur
        {"key": "seuil", "label": "Seuil", "type": "number", "default": 0.5},
    ],
    "outputs": ["au_dessus", "en_dessous"],   # ses sorties
}


async def run(ctx, config, pl):
    """`config` contient les réglages ci-dessus. On rend le nom de la sortie à emprunter."""
    return "au_dessus" if ctx.get("v", 0) >= config["seuil"] else "en_dessous"
```

Trois choses à savoir :

- **le nom du fichier doit être celui du `kind`** (ici `seuil.py`) ;
- `run` rend le **nom d'une sortie**. Rendre `None` revient à prendre `"default"` ;
- un réglage a un `type` parmi huit : `text`, `number`, `bool`, `select`, `color`, `json`,
  `python`, `ref`. Le type `ref` affiche un menu déroulant d'entités — `{"type": "ref", "entity":
  "scene"}` propose la liste des mémoires.

### Le script d'une vue

Une vue peut avoir un script qui s'exécute **une fois, quand un premier écran l'affiche**. C'est
l'endroit pour mettre l'installation dans un état connu : éteindre les retours du contrôleur,
remettre les faders à zéro, allumer les boutons de la bonne couleur.

Si ce script échoue, la vue s'ouvre quand même — tu ne resteras jamais bloqué devant un écran
noir à cause de lui.

### Une macro

*Construire → Macros.* Un script gardé sous un nom, lancé à la main. Voir la [§12](#12-les-macros).

### Ce que chaque endroit sait

Une différence compte vraiment : **un bloc sait sur quel widget et dans quelle vue il tourne ; une
macro ne le sait pas**, puisqu'elle est lancée depuis sa propre page et pas depuis un bouton.

| | bloc / script | script de vue | macro |
|---|---|---|---|
| `pl.view()` sans rien préciser | ✅ la vue courante | ✅ | ❌ erreur |
| `pl.widget("GO")` sans préciser la vue | ✅ | ✅ | ❌ erreur |
| Envoyer au widget courant | ✅ | ❌ | ❌ |
| Se souvenir « pour ce widget » | ✅ | ❌ | ❌ |
| Se souvenir « pour cette vue » | ✅ | ✅ | ❌ |
| Projet utilisé par défaut | celui de la vue | celui de la vue | celui de la macro |

Dans une macro, il faut donc dire **où** : `pl.widget("GO", view="Show")`, ou garder sous la main
ce que `pl.create_widget(...)` t'a rendu.

### Dans les quatre cas

- tu peux écrire `await` directement, sans rien envelopper dans une fonction ;
- tu peux découper en fonctions, elles voient `pl` et `ctx` ;
- tu peux importer les modules Python habituels (`math`, `random`, `json`…) ;
- le code s'exécute **sur le serveur**, avec les droits du serveur. Il n'y a pas de bac à sable :
  ce que tu écris peut lire et écrire tout ce que le serveur peut. C'est un outil local, pas une
  page web ouverte à tous — mais ne copie pas un script venu d'ailleurs sans le lire.

---

## 3. Les règles qui valent partout

Cinq habitudes à prendre. Elles expliquent à elles seules la plupart des « pourquoi ça ne marche
pas ».

### Tu désignes par nom ou par numéro

Toutes les fonctions qui vont chercher quelque chose acceptent les deux :

```python
pl.view("Lecture")          # par nom
pl.view(12)                 # par id
pl.entity("scene", "Noir")  # par nom
pl.entity("scene", 42)      # par id
```

**Préfère le nom.** Il reste le même quand tu exportes et réimportes un projet sur une autre
machine, alors que les numéros changent.

### Deux objets du même nom, c'est une erreur

Si tu as deux mémoires appelées « Noir », `pl.entity("scene", "Noir")` s'arrête avec un message
clair au lieu d'en choisir une au hasard. Désigne-la par son id, ou renomme.

### Ce que tu lis est une copie

`widget.style` te rend une copie. La modifier ne change rien :

```python
pad.style["color"] = "#ff0000"   # ❌ ne fait rien du tout
pad.set(color="#ff0000")         # ✅
```

Même chose pour la position, pour la grille d'une vue et pour le flow d'un widget.

### N'oublie pas `await`

Tout ce qui parle au matériel, aux écrans, au réseau ou à un autre flow s'écrit avec `await` :

```python
await pl.wait(1)
await pad.color("#ff0000")
await pl.audio.play("intro.wav")
```

**Un `await` oublié ne fait rien et ne dit rien.** C'est la première chose à vérifier quand une
ligne semble ignorée. Les fonctions qui ne prennent pas de `await` sont signalées comme telles
dans les pages qui suivent.

### Ce que tu écris est enregistré tout de suite

`set()`, `move()`, `create_...`, `delete_...` écrivent immédiatement. Il n'y a pas de
« valider » ni d'annulation : si ton script s'arrête au milieu, ce qu'il avait déjà fait reste
fait.

---

## 4. `ctx` — ce que ton code sait du déclenchement

`ctx` est un dictionnaire rempli au moment où le flow démarre. Il te dit **qui a déclenché, et
avec quoi**.

Les clés que tu trouveras presque toujours :

| Clé | Contenu |
|---|---|
| `ctx["widget_id"]` | le widget dont le flow tourne |
| `ctx["view_id"]` | la vue où il se trouve |
| `ctx["project_id"]` | le projet |
| `ctx["trigger_source"]` | d'où vient le déclenchement (tableau ci-dessous) |
| `ctx["v"]` | la valeur envoyée, de 0 à 1 — seulement pour un geste physique |

Deux clés de plus servent aux **faders** et aux boutons rotatifs :

| Clé | Contenu |
|---|---|
| `ctx["previous_v"]` | où était le contrôle physique (MIDI) ou l'adresse OSC juste avant ce geste, de 0 à 1 ; `None` si on ne le sait pas. Absente pour un pad, un doigt à l'écran ou une séquence |
| `ctx["shown_v"]` | à **écrire** quand ton code décide de ne pas suivre un geste MIDI ou OSC : la valeur que le fader doit garder à l'écran. Sans elle, il montre la position du contrôle physique |

`ctx["v"]` est ce qui rend un fader utilisable : un pad enfoncé à fond donne `1`, relâché donne
`0`, un fader à mi-course donne `0.5`.

Selon l'origine :

| Ce qui a déclenché | `trigger_source` | En plus |
|---|---|---|
| un appui à l'écran ou sur le Player | `"http"` | — |
| un pad physique MIDI enfoncé | `"midi"` | `v` |
| un pad physique MIDI relâché | `"midi_release"` | `v` vaut alors `0` |
| un message OSC | `"osc"` | `v`, `address`, `args` |
| un horaire du Déclencheur (pack `scheduler`) | `"schedule"` | `v` vaut `1` |
| un bloc d'une séquence | `"sequence"` | `sequence_id`, `block_id` — mais **ni widget ni vue** |
| un autre flow | `"block"` | ce que l'appelant a transmis |
| le script d'une vue | *(absent)* | `view_id`, `project_id` |
| une macro | *(absent)* | `project_id`, `macro_id` |

`ctx` est **partagé par tous les blocs du flow** : ce qu'un bloc y écrit, les suivants le lisent.
C'est le moyen de faire passer une valeur d'un bloc à l'autre.

```python
ctx["niveau"] = ctx.get("v", 0) * 255      # un bloc Script en tête du flow
```

Le bloc **Aiguiller selon l'origine** fait la même chose que lire `trigger_source`, sans écrire de
code.

---

## 5. Lire la structure : vues et widgets

### `pl.view(ref=None)`

Va chercher une vue.

| Ce que tu donnes | |
|---|---|
| rien | la vue dans laquelle ton code tourne |
| un nom | `pl.view("Lecture")` |
| un id | `pl.view(12)` |

Sans rien, dans une macro, tu obtiens une erreur : une macro n'a pas de vue courante.

Le nom est cherché dans **tous les projets**, pas seulement le projet courant.

Ce que tu récupères :

| | |
|---|---|
| `.id` `.name` | son numéro, son nom |
| `.project_id` | le projet auquel elle appartient |
| `.canvas_config` | sa grille : `{"cols": 9, "rows": 11, "cell_size": 62, "gap": 6}` |
| `.widgets()` | tous ses widgets, du premier posé au dernier |
| `.widgets("pad")` | seulement les widgets de cette sorte |
| `.widget(3)` `.widget("GO 1")` | **un** widget de cette vue, par numéro ou par libellé |
| `await .show()` | affiche cette vue sur les écrans connectés |

```python
for pad in pl.view().widgets("pad"):
    await pad.color("#000000")
```

### `pl.views(project_id=None, templates=False)`

La liste des vues, **classées par nom**.

| Paramètre | Par défaut | |
|---|---|---|
| `project_id` | le projet courant | mets un id pour aller voir ailleurs |
| `templates` | `False` | `True` donne les modèles de vue à la place |

### `pl.widget(ref, view=None)`

Va chercher **un** widget.

```python
pl.widget("Master")              # par libellé, dans la vue courante
pl.widget(147)                   # par id
pl.widget(3, view="Réglages")    # le 3e widget d'une autre vue
```

Attention à un piège quand tu donnes un nombre : padloom2 cherche **d'abord un id**, et seulement
s'il n'existe pas, un numéro dans la vue. Si tu veux dire « le 3e widget d'ici », écris
`pl.view().widget(3)` ou `pl.widget(3, view=...)` — sinon tu risques de tomber sur le widget dont
l'id est 3, qui est peut-être dans une autre vue.

Ce que tu récupères :

| Pour lire | |
|---|---|
| `.id` | son numéro unique |
| `.local_no` | son rang dans sa vue |
| `.kind` | quelle sorte de widget c'est |
| `.name` | son libellé (ou `#3` s'il n'en a pas) |
| `.view_id` | la vue où il se trouve |
| `.style` | une **copie** de son apparence |
| `.layout` | une **copie** de sa position |
| `.bindings` | ses liaisons physiques : `[{"id": …, "kind": "midi", "config": {…}}]` |
| `.flow` | son schéma de blocs |

| Pour agir | |
|---|---|
| `.set(couleur=…, libellé=…)` | change son style **et l'enregistre** |
| `.move(col=…, row=…)` | change sa position **et l'enregistre** |
| `await .trigger()` | le déclenche, comme si on appuyait dessus |
| `await .call("nom")` | déclenche un point d'entrée nommé de son flow |
| `await .color("#ff0000")` | le colore à l'écran, **sans enregistrer** |
| `await .value(0.5)` | bouge un fader ou un potentiomètre à l'écran |
| `await .emit("commande", …)` | lui envoie une commande (voir [§9](#9-parler-aux-écrans--couleurs-valeurs-commandes)) |

`set()` et `move()` **complètent** sans effacer le reste : `set(color="#f00")` ne touche pas au
libellé. Ils rendent le widget, donc tu peux enchaîner :

```python
pl.widget("GO 1").set(color="#00ff00").move(col=0, row=0)
```

**`set(color=…)` et `color(…)` ne font pas la même chose** : le premier enregistre la couleur — le
bouton la garde après rechargement. Le second la pousse à l'écran pour un moment, et elle
disparaît au rechargement. Pour un retour visuel pendant une action, c'est `color()` qu'il faut.

### `pl.widgets_bound_to("midi")`

Tous les widgets, **toutes vues confondues**, qui ont une liaison physique de cette sorte. De quoi
éteindre un contrôleur entier sans savoir ce qu'il y a dessus :

```python
for w in pl.widgets_bound_to("midi"):
    await w.color("#000000")
```

Un widget qui a deux liaisons de la même sorte apparaît **deux fois** dans la liste. Si ça te
gêne :

```python
uniques = {w.id: w for w in pl.widgets_bound_to("midi")}.values()
```

### `pl.flow(widget)`

Le schéma de blocs d'un widget, sous la forme `{"nodes": [...], "edges": [...]}` — les cases et
les fils. C'est un raccourci de `pl.widget(x).flow`. Utile pour inspecter ce qui est branché ;
pour en poser un, voir [§7](#7-construire--créer-des-vues-des-widgets-des-flows).

---

## 6. Lire les objets déclarés : entités, périphériques, blocs

### `pl.entity(kind, ref)`

Va chercher une entité, par nom ou par id. Tu récupères un dictionnaire **à plat**.

```python
memoire = pl.entity("scene", "Ouverture")
print(memoire["name"], len(memoire["entries"]))
```

Le kind fait partie de l'identité : demander `pl.entity("fixture", 42)` alors que 42 est une
mémoire ne te rend pas la mémoire, ça échoue. C'est voulu — ça t'évite de travailler sur le
mauvais objet.

### `pl.entities(kind, project_id=None)`

La liste des entités de cette sorte, **classées par nom**.

Deux choses à retenir, elles surprennent tout le monde une fois :

- **le classement est alphabétique**, donc « Mém 10 » arrive juste après « Mém 1 ». Si tu veux
  l'ordre de création, reclasse par id :

  ```python
  memoires = sorted(pl.entities("scene", ctx["project_id"]), key=lambda m: m["id"])
  ```

- **sans `project_id`, tu obtiens les entités de TOUS les projets.** Contrairement à `pl.views()`,
  il n'y a pas de projet par défaut ici. Dans une macro, passe `ctx["project_id"]`.

### `pl.device(ref)` et `pl.devices(kind=None)`

Un périphérique, ou la liste. Même forme à plat, même recherche par nom ou par id.

```python
pl.device("Régie")                # {'id': 2, 'name': 'Régie', 'kind': 'dmx_artnet', 'host': …}
pl.devices("midi")                # tous les ports MIDI déclarés
```

Ces deux-là ne filtrent **jamais** par projet : tu vois les périphériques de toute l'installation.

### `pl.blocks()` et `pl.block(kind)`

La liste des blocs disponibles chez toi, et le détail de l'un d'eux.

```python
for b in pl.blocks():
    print(b["kind"], "—", b["label"], f"({b['pack']})")

pl.block("delay")["source"]       # le code du bloc
```

Pratique pour retrouver le nom exact d'un bloc avant de le poser dans un flow.

---

## 7. Construire : créer des vues, des widgets, des flows

Tout ce qui précède lit. Voici de quoi **écrire** : poser une vue entière, ses boutons, ce qu'il y
a derrière chacun. C'est ce qui rend les macros utiles.

### `pl.create_view(nom, ...)`

Crée une vue et te la rend.

| Paramètre | Par défaut | |
|---|---|---|
| `nom` | — | son nom |
| `cols` `rows` | `8` et `6` | la taille de la grille |
| `cell_size` | `100` | la taille d'une case en pixels |
| `gap` | `12` | l'espace entre deux cases, en pixels |
| `replace` | `False` | voir l'avertissement ci-dessous |
| `project_id` | le projet courant | pour créer ailleurs |

```python
vue = pl.create_view("Show", cols=9, rows=11, cell_size=62, gap=6, replace=True)
```

> ⚠️ **`replace=True` supprime d'abord la vue du même nom**, avec ses boutons, leurs flows et
> leurs liaisons. C'est ce qui te permet de relancer une macro autant de fois que tu veux sans
> accumuler des vues « Show », « Show », « Show ». Mais tout ce que tu avais réglé à la main sur
> l'ancienne est perdu. Sans `replace`, tu obtiens une deuxième vue du même nom.

### `pl.create_widget(vue, kind, style, ...)`

Pose un widget et te le rend.

| Paramètre | |
|---|---|
| `vue` | ce que `create_view` t'a rendu, ou un nom, ou un id |
| `kind` | quelle sorte : `"pad"`, `"slider"`… |
| `style` | un dictionnaire d'apparence : `{"label": "GO", "color": "#3b82f6"}` |
| `col` `row` | où, dans la grille |
| `colspan` `rowspan` | sur combien de cases il s'étale |

```python
pad = pl.create_widget(vue, "pad", {"label": "GO 1", "color": "#3b82f6"}, col=0, row=0)
```

Le style d'un côté, la position de l'autre : c'est le même découpage que `set()` et `move()`.

### `pl.set_flow(widget, blocs)`

Pose une **suite** de blocs derrière le déclencheur. Chaque bloc est un couple
`(kind, réglages)` :

```python
pl.set_flow(pad, [
    ("delay", {"seconds": 1}),
    ("panic", {}),
])
```

Tu peux ajouter un **troisième élément** pour dire de quelle sortie du bloc la suite repart. Sans
lui, on part de la sortie par défaut, donc la suite s'exécute quoi qu'il arrive :

```python
pl.set_flow(pad, [
    ("condition", {"expression": "v > 0"}, "true"),   # la suite ne part que de "true"
    ("panic", {}),
])
```

Deux limites :

- `set_flow` **remplace tout** le flow existant du widget ;
- il ne sait poser qu'une **suite en ligne**. Pour une condition avec ses deux branches
  branchées différemment, c'est `set_flow_graph` ci-dessous.

### `pl.set_flow_graph(widget, graphe)`

Pose un schéma complet, cases et fils décrits un par un. Plus verbeux, mais tout est possible :

```python
pl.set_flow_graph(pad, {
    "nodes": [
        {"id": "t",  "type": "trigger",   "data": {}},
        {"id": "c",  "type": "condition", "data": {"expression": "v > 0.5"}},
        {"id": "up", "type": "set_color", "data": {"color": "#ff0000"}},
        {"id": "dn", "type": "set_color", "data": {"color": "#000000"}},
    ],
    "edges": [
        {"id": "e0", "source": "t", "target": "c"},
        {"id": "e1", "source": "c", "target": "up", "sourceHandle": "true"},
        {"id": "e2", "source": "c", "target": "dn", "sourceHandle": "false"},
    ],
})
```

- chaque case a un `id` que tu choisis, un `type` (le kind du bloc) et ses réglages dans `data` ;
- chaque fil relie une `source` à une `target` ;
- `sourceHandle` dit de quelle sortie il part. Sans lui, le fil part de **toutes** les sorties.

Un flow peut aussi exposer des **points d'entrée nommés** : pose une case de type `call_entry`
avec `{"name": "allumer"}`, et un autre widget pourra l'appeler par ce nom
(voir [§8](#8-agir--attendre-déclencher-couper-appeler)).

### `pl.bind(widget, "midi", ...)`

Associe un pad physique à un widget.

| Réglage | |
|---|---|
| `device_id` | le port MIDI concerné |
| `message` | `"note"` pour un pad, `"control_change"` pour un fader ou un potentiomètre |
| `note` | le numéro du pad, si `message="note"` |
| `controller` | le numéro du fader, si `message="control_change"` |
| `channel` | le canal MIDI, de 0 à 15 |

```python
pl.bind(pad, "midi", device_id=2, message="note", note=32, channel=0)          # l'appui
pl.bind(pad, "midi_release", device_id=2, message="note", note=32, channel=0)  # le relâchement
```

L'appui et le relâchement décrivent le **même** pad : mêmes réglages, seule la sorte change.

> **L'OSC ne s'attache pas comme ça.** Une adresse OSC se règle sur le bloc Déclencheur du flow,
> pas comme une liaison. En code, c'est `{"id": "t", "type": "trigger", "data": {"osc_address":
> "/go"}}` dans un `set_flow_graph`. Les jokers marchent : `/cue/*/go`.
>
> Conséquence : `pl.bind(w, "osc", …)` ne sert à rien, et `pl.widgets_bound_to("osc")` te rend une
> liste vide.

### Créer, modifier et supprimer des entités

```python
pl.create_entity("scene", "Ouverture", entries=[])
pl.update_entity("scene", "Ouverture", name="Ouverture (bis)")
pl.delete_entity("scene", "Ouverture")
```

> ⚠️ **`update_entity` remplace les données, il ne les complète pas.** C'est l'inverse de
> `widget.set()`, et c'est le piège le plus fréquent. Pour modifier un seul champ, relis l'entité
> d'abord :
>
> ```python
> memoire = pl.entity("scene", "Mém 3")
> pl.update_entity("scene", memoire["id"],
>                  entries=memoire["entries"] + [{"device_id": 2, "channel": 7, "value": 255}])
> ```
>
> Si tu ne passes que `name=`, seul le nom change et les données sont intactes.

Supprimer une entité ne prévient pas les blocs qui s'en servaient : un bloc réglé sur une mémoire
supprimée pointera dans le vide, exactement comme si tu l'avais supprimée depuis l'interface.

### Supprimer une vue ou un widget

```python
pl.delete_view("Show")          # la vue, ses widgets, leurs flows et leurs liaisons
pl.delete_widget("GO 1")        # le widget, son flow et ses liaisons
```

Irréversible, sans confirmation.

### Un exemple qui tient debout

```python
projet = ctx["project_id"]
vue = pl.create_view("Show", cols=8, rows=8, cell_size=62, gap=6, replace=True)

for col, memoire in enumerate(sorted(pl.entities("scene", projet), key=lambda m: m["id"])[:8]):
    pad = pl.create_widget(vue, "pad", {"label": memoire["name"], "color": "#3b82f6"},
                           col=col, row=0)
    pl.set_flow(pad, [("recall_scene", {"scene_id": memoire["id"], "fade": 1.0})])
    pl.bind(pad, "midi", device_id=2, message="note", note=col, channel=0)

print(f"{len(vue.widgets())} boutons posés")
```

---

## 8. Agir : attendre, déclencher, couper, appeler

### `await pl.wait(secondes)`

Attend, sans bloquer le reste de l'installation.

```python
await pl.wait(0.5)
```

Deux propriétés importantes :

- **c'est précis sur la durée** : `await pl.wait(600)` attend dix minutes, pas dix minutes et
  quelques secondes ;
- **un arrêt d'urgence l'interrompt.** Si quelqu'un déclenche un Panic pendant l'attente, la suite
  de cette branche ne s'exécute pas. C'est exactement ce qu'on veut : une lumière programmée pour
  s'allumer dans 3 secondes ne doit pas s'allumer après un arrêt d'urgence.

### `await pl.panic()`

Coupe tout : le son, la lumière, les séquences, les effets, les attentes en cours. Chaque pack
arrête ce qui le concerne.

Si un pack n'arrive pas à couper, les autres coupent quand même.

### `await pl.call(widget_id, "nom")` et `await pl.call_local(numéro, "nom")`

Déclenche un **point d'entrée nommé** du flow d'un autre widget — une sorte de fonction que ce
widget expose. Le widget qui appelle n'a pas besoin de savoir ce que l'autre fait : seulement le
nom.

```python
await pl.call(pl.widget("Ambiance").id, "allumer")
await pl.call_local(4, "allumer")       # le 4e widget de cette vue
```

Pour que ça marche, le flow visé doit contenir une case `call_entry` nommée `allumer` — ça se pose
dans l'éditeur de blocs, ou avec `set_flow_graph`.

Deux mises en garde :

- **rien n'empêche une boucle infinie.** Si A appelle B et B rappelle A, ça tourne jusqu'à
  l'erreur ;
- `call_local` a besoin de savoir dans quelle vue chercher : il ne marche pas dans une macro.

### `await widget.trigger()`

Déclenche le flow d'un widget comme si on appuyait dessus — tous ses déclencheurs, pas un point
d'entrée nommé.

```python
await pl.widget("Noir général").trigger()
```

### `pl.widget_id(numéro)`

Traduit un numéro de widget (son rang dans la vue courante) en son id. Sans `await`.

### `await pl.fire("nom_de_sortie")`

Réservé à l'écriture d'un bloc. Permet d'emprunter une sortie **avant** que ton bloc ait fini de
travailler : un bloc qui joue un son peut signaler « c'est parti » tout de suite, pendant que le
son continue.

```python
async def run(ctx, config, pl):
    await pl.fire("demarre")         # la branche "demarre" part maintenant
    await pl.audio.play(config["fichier"])
    return "termine"                 # celle-ci partira à la fin du morceau
```

Hors d'un bloc (dans une macro, dans un script de vue), ça n'a pas de sens et tu obtiens une
erreur.

### `await pl.http.call(méthode, url, json=None)`

Un appel HTTP vers autre chose — une passerelle, un boîtier, une API.

```python
r = await pl.http.call("POST", "http://192.168.1.50/api/cue", json={"go": 1})
if r.status_code != 200:
    print("le boîtier n'a pas répondu correctement :", r.text)
```

L'appel abandonne au bout de **5 secondes**. Un code d'erreur ne fait pas échouer ton script :
c'est à toi de regarder `status_code`.

### `pl.session`

L'accès direct à la base de données, pour ce que `pl` ne sait pas encore faire. Si tu en as
besoin souvent, c'est probablement qu'il manque un verbe — signale-le plutôt que de t'installer
dedans.

---

## 9. Parler aux écrans : couleurs, valeurs, commandes

Trois façons de pousser quelque chose vers les écrans qui affichent une vue. Aucune n'est
enregistrée : tout revient à la normale au rechargement.

```python
await pad.color("#ff8800")     # colorer un bouton
await fader.value(0.75)        # bouger un fader ou un potentiomètre
```

### `await pl.emit(widget_id, commande, ...)`

Envoie **n'importe quoi** à un widget, à charge pour lui de comprendre. C'est ce qui permet à un
widget spécialisé — un minuteur, une check-list, un afficheur — de recevoir ce dont il a besoin.

```python
await pl.emit(command="set_remaining", seconds=30)          # au widget courant
await pl.emit(pl.widget("Décompte").id, "set_remaining", seconds=30)   # à un autre
```

Sans `widget_id`, c'est le widget dont le flow tourne qui reçoit — donc ça ne marche ni dans une
macro ni dans le script d'une vue, où il n'y a pas de widget courant.

Quelles commandes un widget comprend, c'est le widget qui le décide. Si tu écris le tien, tu
inventes le vocabulaire que tu veux.

---

## 10. Se souvenir de quelque chose : `pl.state`

Un flow oublie tout entre deux appuis. `pl.state` est le petit carnet où retenir quelque chose :
un numéro de banque, un préréglage, « on a déjà fait l'annonce ».

```python
pl.state.set("banque", 2)
pl.state.get("banque", 1)          # 1 est la valeur si rien n'a été retenu
pl.state.toggle("armé")            # bascule un oui/non et rend le nouvel état
pl.state.clear()                   # oublie tout
```

Pas besoin d'`await`.

### Les trois portées

À qui appartient ce que tu retiens :

| Portée | Qui le voit | Pour quoi |
|---|---|---|
| `"global"` *(par défaut)* | toute l'installation | un mode d'exploitation valable partout |
| `"view"` | seulement la vue en cours | deux vues qui ne se marchent pas dessus |
| `"widget"` | seulement le widget en cours | l'état allumé/éteint d'un bouton |

```python
pl.state.set("préréglage", "chaud", scope="view")
pl.state.toggle("armé", scope="widget")        # → True, puis False, puis True…
pl.state.clear(scope="view")
```

padloom2 remplit tout seul « quelle vue » et « quel widget » à partir du flow en cours. Dans une
macro il n'y en a pas, donc ces deux portées n'y sont pas utilisables.

Un nom est déjà pris, dans la portée `"widget"` : **`fader_value`**, la valeur qu'un fader physique doit
rejoindre quand le bloc *Reprise douce d'un fader* le retient. Tu peux l'écrire si ton script change ce que ce
fader commande :

```python
pl.state.set("fader_value", 0.5, scope="widget", scope_id=pl.widget("Face").id)
```

### Ce n'est pas enregistré

**Tout est oublié au redémarrage du serveur.** Si tu veux qu'une information survive, écris-la
ailleurs : dans le style d'un widget (`pl.widget(x).set(...)`) ou dans une entité.

### Les compteurs de GO

Pour un bouton qui avance dans une liste à chaque appui :

```python
pl.state.next_step("go", 4, loop=True)    # 1, puis 2, 3, 4, 1, 2…
pl.state.reset_steps("go")                # repart à 1
```

Les compteurs sont partagés **par leur nom** : un bouton « GO » et un bouton « retour au début »
qui utilisent tous les deux `"go"` agissent sur le même compteur. C'est ce que fait le bloc
**Étape suivante**, sans code.

---

## 11. Ce que les packs ajoutent : son, lumière, MIDI, OSC

Ces verbes n'existent que si le pack correspondant est installé.

| Tu écris | Il te faut le pack |
|---|---|
| `pl.audio.…` | `audio` |
| `pl.dmx.…` et `pl.effects.…` | `dmx` |
| `pl.midi.…` | `midi` |
| `pl.osc.…` | `osc` |
| `pl.hue.…` | `hue` |
| `pl.sequence.…` | `sequences` |

### Le son — `pl.audio`

Le **canal** est un nom que tu choisis, pas une sortie physique : c'est une « piste ». Deux sons
lancés sur le même canal se disputent la place ; sur deux canaux différents, ils se superposent.
Par défaut, le canal s'appelle `"principal"`.

Un chemin de fichier est cherché dans la bibliothèque de sons ; un chemin complet est pris tel
quel.

```python
await pl.audio.play("ambiances/pluie.wav", channel="fond")
await pl.audio.fade_out("fond", 3)
```

| | |
|---|---|
| `await pl.audio.play(fichier, channel=…, mode=…, start_at=…, volume=…)` | **rend la main à la fin du morceau** |
| `await pl.audio.fade_in(fichier, secondes, channel=…, start_at=…, volume=…)` | monte du silence à `volume` ; coupe net ce qui jouait sur le canal. Rend la main à la fin du morceau |
| `await pl.audio.crossfade(fichier, secondes, channel=…, start_at=…, volume=…)` | pareil, mais le son en cours descend en même temps, puis s'arrête. Rend la main à la fin du nouveau morceau |
| `await pl.audio.play_excerpt(fichier, début, fin, lectures, channel=…, volume=…, fade=…)` | joue le passage de `début` à `fin`, en secondes dans le fichier ; `fin=None` va jusqu'au bout. `lectures` vaut 1, et 0 = sans fin. `fade` fait monter la première lecture depuis le silence, en secondes. Coupe net ce qui jouait sur le canal. Rend la main après la dernière lecture ; un passage impossible lève une erreur et ne coupe rien |
| `await pl.audio.preload(fichier)` | prépare un son pour qu'il démarre instantanément |
| `pl.audio.stop(canal)` | arrête net |
| `await pl.audio.fade_volume(canal, cible, secondes)` | glisse le volume (0 à 1). Pendant un `fade_in`, les deux se cumulent : le son arrive à `cible` |
| `await pl.audio.fade_out(canal, secondes)` | descend à zéro puis arrête |
| `pl.audio.status(canal)` | `"stopped"`, `"playing"` ou `"paused"` |
| `pl.audio.pause(canal)` · `.resume(canal)` | |
| `pl.audio.set_volume(canal, volume)` | de 0 à 1 ; les sons superposés suivent, dans la même proportion |
| `pl.audio.set_lowpass(canal, ouverture)` | filtre passe-bas : 1 = ouvert, 0 = fermé (il ne reste que le grave) |
| `pl.audio.set_highpass(canal, ouverture)` | filtre passe-haut : 1 = ouvert, 0 = fermé (le grave a disparu) |
| `pl.audio.set_eq_low(canal, gain)` · `.set_eq_mid(…)` · `.set_eq_high(…)` | égaliseur : 0,5 = intact, 0 = la bande disparaît presque (−24 dB), 1 = poussée (+6 dB) |
| `pl.audio.set_delay(canal, quantité, time_ms=375, feedback=0.35)` | écho ; quantité 0 coupe l'effet |
| `pl.audio.set_reverb(canal, quantité, size=0.6, damping=0.5)` | reverb ; quantité 0 coupe l'effet |
| `pl.audio.set_speed(canal, vitesse)` | 1 = normale, 1.05 = 5 % plus vite, de 0.5 à 2 ; la hauteur du son suit. Un nouveau son repart à 1 |
| `pl.audio.speed(canal)` | la vitesse en cours ; `None` si rien ne joue |
| `pl.audio.position(canal)` | où en est le morceau, en secondes dans le fichier ; `None` si rien ne joue. À prendre pour se déplacer : `seek(canal, position + 2)` |
| `pl.audio.heard(canal)` | ce qu'on **entend** à cet instant, en secondes dans le fichier. `position` a quelques centièmes d'avance, le son préparé que la carte n'a pas encore joué. À prendre pour noter un appui en rythme ou comparer deux canaux |
| `pl.audio.seek(canal, secondes)` | se déplacer dans le morceau ; dans un extrait, sans sortir du passage |
| `pl.audio.loop_mark_start(canal)` · `.loop_mark_end(canal)` · `.loop_clear(canal)` | poser une boucle en direct |
| `pl.audio.current_widget(canal)` | quel bouton a lancé ce qui joue |

`mode` vaut `"exclusive"` (par défaut : ça remplace ce qui jouait sur ce canal) ou `"layer"` (ça
se superpose).

Un script qui attend un morceau (`play`, `fade_in`, `crossfade`, `play_excerpt`) est interrompu à cet endroit quand un
autre son prend sa place sur le canal : les lignes suivantes ne s'exécutent pas.

**`play` ne rend la main qu'à la fin du morceau.** Un bloc branché derrière attendra donc la fin —
souvent ce que tu veux, parfois surprenant. Pour enchaîner tout de suite, utilise `pl.fire` depuis
un bloc.

### La lumière — `pl.dmx` et `pl.effects`

```python
await pl.dmx.send(2, {1: 255, 2: 128, 3: 0})          # tout de suite
await pl.dmx.send(2, {1: 0}, fade=3)                  # en fondu de 3 secondes
```

`pl.dmx.send(device_id, valeurs, fade=0)` — `valeurs` est un dictionnaire `{canal: niveau}`, les
canaux vont de 1 à 512 et les niveaux de 0 à 255.

Avec un `fade`, l'appel **rend la main à la fin du fondu** : ce qui est branché derrière attend
que le fondu soit fini. Si un autre envoi prend la main sur ces canaux entre-temps, le fondu
s'arrête là et sa branche aussi.

Le niveau général (grand master) s'applique en dernier : ce qui sort réellement peut être plus bas
que ce que tu as demandé.

Les **effets** animent des canaux en continu (une respiration, un chenillard) :

```python
await pl.effects.start("respiration", [(2, 1), (2, 5)], shape="sine", period=4, lo=40, hi=255)
await pl.effects.stop("respiration")
```

| Réglage | Par défaut | |
|---|---|---|
| `shape` | `"sine"` | `sine`, `triangle`, `square`, `chase`, `random`, `hold` |
| `period` | `2.0` | la durée d'un cycle, en secondes |
| `lo` `hi` | `0` `255` | entre quelles valeurs ça oscille |
| `spread` | `0.0` | de 0 à 1 : décale les canaux les uns par rapport aux autres (chenillard) |
| `width` | `1` | la largeur du motif |
| `duration` | `0.0` | `0` = jusqu'à l'arrêt ; sinon, en secondes |
| `restore` | `True` | remet les valeurs d'avant en s'arrêtant |

Le premier argument est le **nom** de l'effet : relancer le même nom remplace l'effet en cours, et
c'est ce nom qui sert à l'arrêter. `await pl.effects.stop_all()` arrête tout.

### Le MIDI — `pl.midi`

Envoyer un message vers un appareil MIDI. Pas d'`await`.

```python
pl.midi.send(2, "note_on", note=36, velocity=127, channel=0)
pl.midi.send(2, "control_change", control=7, value=64, channel=0)
```

### L'OSC — `pl.osc`

```python
pl.osc.send(3, "/cue/1/go", [1.0])
```

Pas d'`await`. Le deuxième argument est l'adresse, le troisième la liste des valeurs.

### Les lampes Hue — `pl.hue`

```python
await pl.hue.set_brightness(7, 200)   # 7 = id d'une lampe déclarée, luminosité 1-254
await pl.hue.set_power(7, True)
```

`pl.hue.set_brightness(light_id, bri)` règle la luminosité (1-254) sans toucher à l'allumage — une
lampe éteinte garde ce niveau en mémoire et repart dessus. `pl.hue.set_power(light_id, on)` allume
ou éteint sans changer la luminosité déjà réglée. Les deux visent une lampe déclarée dans
*Déclarer → Lampes Hue*.

### Les séquences — `pl.sequence`

```python
await pl.sequence.play(sequence_id, loop=False, from_pos=0.0)
await pl.sequence.stop(sequence_id)
await pl.sequence.pause(sequence_id)
await pl.sequence.resume(sequence_id)
```

`from_pos` est une position en secondes. `stop`, `pause` et `resume` rendent `False` si la
séquence ne tournait pas.

---

## 12. Les macros

Une macro est un **script gardé sous un nom**, qu'on relance d'un clic depuis *Construire →
Macros*.

À quoi ça sert : quand une vue reproduit la disposition d'un contrôleur — 64 pads, 9 faders,
chacun avec ce qu'il déclenche et son pad physique —, l'écrire prend dix minutes contre une soirée
de clics. Et surtout, tu peux la relancer après avoir changé d'avis sur une couleur.

### L'écrire et la lancer

**+ Ajouter** ouvre l'éditeur avec un exemple qui marche. Tu donnes un nom, tu écris le code, et
**▶ Exécuter** l'enregistre puis la lance.

Le résultat s'affiche en dessous :

- ce que ton script a affiché avec `print()` — c'est ton seul compte rendu, sers-t'en ;
- ou l'erreur, **avec le numéro de ligne dans ton script**.

L'autocomplétion de l'éditeur propose les verbes de `pl`.

### Ce qu'une macro sait, et ne sait pas

Une macro n'est lancée par aucun bouton. Elle n'a donc **ni widget courant, ni vue courante** :

```python
pl.widget("GO")               # ❌ erreur : padloom2 ne sait pas où chercher
pl.widget("GO", view="Show")  # ✅
```

Le plus simple est de garder sous la main ce que les verbes de création te rendent :

```python
vue = pl.create_view("Show", cols=8, rows=8, replace=True)
pad = pl.create_widget(vue, "pad", {"label": "GO"}, col=0, row=0)
pl.set_flow(pad, [("panic", {})])       # `pad` est déjà là, rien à rechercher
```

Elle connaît en revanche son **projet** : `ctx["project_id"]`, et c'est lui qu'utilisent
`pl.create_view` et `pl.create_entity` par défaut.

### Trois choses à savoir avant de lancer

- **Une macro qui échoue s'arrête en chemin, et ce qu'elle a déjà fait reste fait.** Il n'y a pas
  d'annulation. La bonne réaction est de corriger et de relancer avec `replace=True`, pas de
  nettoyer à la main.
- **`replace=True` écrase la vue du même nom**, avec tout ce que tu avais réglé dessus.
- **Une vue déjà ouverte se met à jour toute seule.** Un écran qui l'affiche reprend la nouvelle
  disposition ; si tu étais en train de l'éditer, l'éditeur te propose un bouton « Recharger »
  plutôt que d'écraser ton travail en cours.

### C'est du Python ordinaire

Une macro de 300 lignes se découpe en fonctions, qui voient `pl` et `ctx` :

```python
def poser_rangee(vue, ligne, libelles):
    for col, libelle in enumerate(libelles):
        pad = pl.create_widget(vue, "pad", {"label": libelle}, col=col, row=ligne)
        pl.set_flow(pad, [("panic", {})])

vue = pl.create_view("Show", cols=8, rows=8, replace=True)
poser_rangee(vue, 0, ["GO 1", "GO 2", "GO 3"])
```

---

## 13. Quand ça se passe mal

### Où voir l'erreur

| Ton code est… | L'erreur apparaît… |
|---|---|
| dans une macro | sous l'éditeur, avec le numéro de ligne |
| dans un bloc | dans le panneau « Tester » de l'éditeur de blocs |
| dans le script d'une vue | nulle part : la vue s'ouvre quand même, silencieusement |

**Un bloc qui échoue n'arrête pas le reste du flow** : cette branche s'arrête, les autres
continuent. C'est voulu — un projecteur débranché ne doit pas empêcher le son de partir.

### Les messages que tu verras le plus souvent

| Message | Ce qui s'est passé |
|---|---|
| `Vue « Show » introuvable` | le nom est mal orthographié, ou l'objet est dans un autre projet |
| `… : 2 correspondances, préciser par id` | deux objets portent ce nom |
| `Aucune vue courante : préciser un id ou un nom` | tu es dans une macro : dis quelle vue |
| `Aucun widget courant : préciser widget_id` | pareil, pour un envoi à l'écran |
| `Device 2 introuvable ou n'est pas MIDI` | mauvais périphérique, ou mauvaise sorte |
| `'Pl' object has no attribute 'audio'` | le pack correspondant n'est pas installé |

### La liste des choses à vérifier

Quand « ça ne fait rien » :

1. **un `await` oublié** — de loin la cause la plus fréquente ;
2. **une faute de frappe dans un kind** : `pl.entities("scenes")` rend une liste vide sans rien
   dire, parce que le kind est `"scene"` ;
3. **un `project_id` oublié** dans `pl.entities`, qui te rend les objets de tous les projets ;
4. **`pl.widget(3)`** qui attrape le widget d'id 3 au lieu du 3e de ta vue ;
5. **`update_entity`** qui a remplacé les données au lieu de les compléter ;
6. **`set(color=…)` au lieu de `color(…)`**, ou l'inverse : l'un enregistre, l'autre pas.

---

## 14. Recettes

### Éteindre tous les retours d'un contrôleur

```python
for w in {x.id: x for x in pl.widgets_bound_to("midi")}.values():
    await w.color("#000000")
```

### Un tour de chauffe : allumer les boutons l'un après l'autre

```python
pads = pl.view().widgets("pad")

for pad in pads:
    await pad.color("#ffaa00")
    await pl.wait(0.05)

for pad in pads:
    await pad.color(pad.style.get("color", "#333333"))   # chacun reprend sa couleur
```

### Un bouton qui bascule entre deux états

```python
allume = pl.state.toggle("on", scope="widget")
await pl.widget(ctx["widget_id"]).color("#00ff00" if allume else "#333333")
```

### Un décompte affiché sur un widget minuteur

```python
for restant in range(10, -1, -1):
    await pl.emit(pl.widget("Décompte").id, "set_remaining", seconds=restant)
    await pl.wait(1)
```

### Un fader qui pilote un canal DMX

Dans un bloc Script, sur un widget fader :

```python
niveau = round(ctx.get("v", 0) * 255)
await pl.dmx.send(2, {12: niveau})
```

### Relancer une vue complète à l'identique

Voir l'exemple de la [§7](#7-construire--créer-des-vues-des-widgets-des-flows) : une macro avec
`replace=True`, qu'on relance autant de fois qu'on veut.
