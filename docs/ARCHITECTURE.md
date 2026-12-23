# Architecture — padloom2

Vue d'ensemble technique. Le **comment** est ici, le **quoi** dans `CAHIER_DES_CHARGES.md`, le
**pourquoi** des choix non triviaux dans `.dev/DECISIONS.md`.

> Réécrit le 24/09/2026 à la fin de R4b. L'architecture décrite avant (un noyau qui connaissait
> les projecteurs, les mémoires et le MIDI) n'existe plus — cf. DEC-77 à DEC-83.

## Le principe, en une page

padloom2 se lit en deux couches, et **une seule des deux a le droit de connaître un domaine**.

```
       noyau                                packs
  ┌──────────────────┐            ┌────────────────────────────┐
  │ projets, vues,   │            │ base · midi · dmx · osc    │
  │ widgets, flows,  │ ◄────────  │ audio · sequences          │
  │ devices,         │  déclarent │                            │
  │ entities,        │            │ blocs, widgets, pages,     │
  │ bindings, player │            │ champs, kinds de device,   │
  └──────────────────┘            │ types d'entité, helpers pl │
   ne sait rien de                └────────────────────────────┘
   la lumière ni du son            un dossier = un pack
```

Le noyau ne nomme aucun protocole, aucun projecteur, aucun son. C'est vérifiable :

```bash
python3 .dev/check_core_is_generic.py    # sortie 0 = noyau propre
```

Un pack est **un dossier qu'on glob** : pas de manifeste, pas de version, pas d'installeur, pas
de résolution de dépendances. Un pack n'importe jamais un autre pack. Supprimer son dossier retire
ses blocs, ses widgets, ses pages, ses types d'entités — backend **et** frontend.

## Structure du dépôt

```
backend/                      LE NOYAU — aucun domaine
  main.py                     app FastAPI + lifespan (charge les packs, démarre/arrête)
  db.py  errors.py            engine/session ; exceptions métier
  models/                     8 tables : project, view, view_version, widget, block_flow,
                              device, entity, binding
  schemas/  routers/  services/   I/O API · endpoints · logique testable
  blocks/engine.py            interprète un graphe {nodes, edges} in-process
  blocks/library.py           charge un bloc = un fichier .py (le fichier EST la donnée)
  blocks/pl.py                la façade offerte au code d'un bloc — aucun domaine dedans
  entities.py                 registre des `kind` d'entité (lister/valider/décrire)
  entity_sources.py           les 3 kinds du noyau : device, view, widget
  extensions.py               LE point de branchement des packs (cf. plus bas)
  pack_loader.py              glob de packs/, setup(app) / start() / stop()
  runtime_state.py            état runtime générique (on/off par widget, compteurs de pas)
  live.py                     diffusion WebSocket vers les Players + vue affichée par connexion

packs/<nom>/                  UN DOMAINE, backend et frontend ensemble
  __init__.py                 setup(app) : déclare tout ce que ce pack apporte
  blocks/*.py                 un fichier = un bloc (BLOCK + async run)
  router.py  api.py           ses routes HTTP · ses schémas
  transport.py                ses kinds de Device et comment leur envoyer
  entities.py                 ses types d'Entity
  widgets/<kind>/             meta.ts + Widget.svelte (+ Editor.svelte)
  pages/<nom>/                meta.ts + Page.svelte, servies par /p/[...path] ; `nav` les met
                              au menu, `menu: 'build'` dans Construire (Déclarer sinon)
  fields/<type>.svelte        un rendu de champ en plus du vocabulaire figé
  devices/<kind>.svelte       le formulaire de config d'un Device
  devices/icons/<kind>.svelte sa pastille
  bindings/<kind>.svelte      l'éditeur d'un déclencheur externe
  trigger/<nom>.svelte        un réglage de déclenchement porté par le nœud lui-même
  meta.ts                     son nom dans l'interface (titres de section des palettes)
  api.ts  types.ts            ses routes côté client · ses types
  live.ts                     sa part de l'état live poussé au Player
  completions.ts              les complétions de `pl.<pack>.*` dans l'éditeur de code
  ui/                         ses composants internes, utilisés par ses seuls widgets/pages

frontend/                     SvelteKit (Svelte 5 runes, TS strict), adapter-static (SPA servie par le backend)
  src/routes/                 vues, éditeur de vue, éditeur de blocs, devices, projets,
                              /entities/[kind] (page générique), /p/[...path] (pages de packs),
                              /player/[id] (plein écran), /blocks-library (éditer un bloc perso)
  src/lib/packs/components.ts registres de composants de packs (le tableau des conventions y est)
  src/lib/{widgets,pages,fields,live}/registry.ts    un `import.meta.glob` chacun
  src/lib/blocks/             canvas de blocs : node-kinds.ts (les 2 points d'entrée natifs),
                              library-kinds.ts (le catalogue venu de l'API), FlowNode.svelte
                              (un seul composant de rendu), ConfigPanel, BlockPalette
  src/lib/fields/             le moteur de champs, commun aux blocs, widgets et entités
  src/lib/api.ts              appels API du noyau, typés — jamais de fetch dans un composant
```

## Comment un pack se branche

Tout passe par `backend/extensions.py` côté serveur, et par un `import.meta.glob` côté client.
Il n'y a pas d'autre porte.

**Côté backend**, dans `setup(app)` :

| Appel | Ce que ça apporte |
|---|---|
| `app.include_router(...)` | les routes du pack |
| `extensions.register_device_kind(...)` | un `kind` de Device, son libellé, ses ports |
| `entities.register(kind, lister, …)` | un type d'entité, ses champs, sa page, son `scoped` |
| `extensions.register_pl_api(nom, cls)` | `pl.<nom>` dans le code d'un bloc |
| `extensions.on(événement, fn)` | `panic`, `view_shown`, `device_changed`, `flow_changed` ; `show_check`, émis par le pack `verification` : y ajouter ce que seul ton pack sait vérifier (`report.problem`, `report.unknown`, `report.ok`) |
| `extensions.register_led_sink(fn)` | un puits, pour qu'un pack pousse sans importer l'autre |
| `extensions.register_led_bulk_sink(fn)` | le même puits, pour plusieurs widgets d'un coup |
| `extensions.register_file_store(fn)` | ses fichiers dans l'archive de projet |

Deux règles apprises à la dure (DEC-81) : un hook reçoit **la session en cours** (ouvrir la sienne
a noirci la vraie base depuis un test), et on enregistre des **fonctions**, pas des valeurs (une
liste de ports capturée au démarrage est fausse dès qu'on branche un appareil).

**Côté frontend**, un pack dépose un fichier dans un dossier convenu — les sept conventions sont
listées, avec leurs clés, en tête de `src/lib/packs/components.ts`. Quand un pack manque, le noyau
affiche un repli honnête (un champ texte, une pastille neutre, « non supporté »), jamais une erreur.

## Le flow de blocs

Un widget a zéro ou un `BlockFlow` : un graphe `{nodes, edges}` en JSON, interprété tel quel,
sans compilation. `blocks/engine.py` part des nœuds d'entrée (`trigger`, `call_entry` — les deux
seuls types natifs, qui ne sont pas des blocs) et suit les arêtes. Chaque autre nœud est un bloc
bibliothèque : un fichier `.py` qui expose `BLOCK` (son catalogue : champs, sorties, catégorie)
et `async def run(ctx, config, pl)`.

Le code d'un bloc ne voit le reste du monde qu'à travers `pl` (cf. `docs/pl.md`). Les packs y
greffent leurs propres namespaces — `pl.dmx`, `pl.audio`… — si bien qu'un script écrit avant la
refonte continue de fonctionner, et cesse de fonctionner si on retire le pack concerné, ce qui est
exactement le comportement voulu.

Un flow tourne **in-process** : pas de file, pas de worker. C'est un choix documenté
(`CAHIER_DES_CHARGES.md` §1) après l'incident de latence de flowmatic.

## L'état live

Le Player ouvre un WebSocket (`/ws`), annonce la vue qu'il affiche (`hello`), et reçoit ce que les
blocs poussent. L'objet poussé aux widgets a deux parts :

```ts
LiveState = { value?, color?, command?, pack: Record<string, unknown> }
```

`value`, `color` et `command` sont du noyau : ce qu'un bloc pousse vers UN widget, quel que soit le
domaine. Tout le reste vit dans `pack` — une part par pack, remplie par son `live.ts`
(`live.pack.dmx`, `live.pack.audio`…). Le noyau ne sait pas ce qu'il y a dedans ; un widget lit la
part de son propre pack, dont il connaît la forme.

## Schéma de données

Huit tables, aucune notion de domaine (cf. `CAHIER_DES_CHARGES.md` §4 pour le modèle conceptuel) :

- `Project(name)`
- `View(project_id, name, description, canvas_mode, canvas_config, init_script, is_template)`
- `ViewVersion(view_id, …)` — historique d'une vue avec ses widgets et leurs flows
- `Widget(view_id, local_no, kind: str libre, layout, style)`
- `BlockFlow(widget_id UNIQUE, graph_data)`
- `Device(project_id, kind: str libre, name, config)`
- `Entity(project_id nullable, kind: str libre, name, data)`
- `Binding(widget_id, kind: str libre, config)` — plusieurs par widget, de kinds différents

`kind` est partout une **chaîne libre** : un pack ajoute un type de widget, de device, d'entité ou
de déclencheur sans migration. Ce qu'on perd volontairement : les colonnes typées et les FK vers
un device, assumé pour un outil local et mono-opérateur sur SQLite (DEC-80).

FK SQLite activées (`PRAGMA foreign_keys=ON`, `backend/db.py`). Cascades : View→Widget→BlockFlow,
View→ViewVersion, Widget→Binding, Project→{View, Device, Entity}. Migrations dans
`backend/alembic/versions/`, une par feature.

## Avant de livrer

```bash
python3 .dev/check_core_is_generic.py      # invariant 1
cd backend && .venv/bin/python -m pytest -q
cd frontend && npm run check && npm run lint
```

Et le test qui compte, celui de la refonte : supprimer `packs/dmx/`, `packs/audio/` et
`packs/sequences/` doit laisser une application qui se construit, démarre, s'utilise, et ne
prononce nulle part le mot « projecteur ».
