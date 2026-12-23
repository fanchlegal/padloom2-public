# Guide de padloom2

padloom2 sert à construire des **surfaces de contrôle** : des écrans tactiles avec des boutons,
des faders et des afficheurs, qui déclenchent ce que tu veux quand on les actionne. Tu les
prépares dans l'éditeur, puis tu t'en sers en direct depuis le **Player**, en plein écran.

Ce qu'il y a derrière un bouton n'est pas imposé par l'outil. Aujourd'hui padloom2 sait parler
lumière (DMX), son, MIDI, OSC et HTTP, et dérouler des timelines. Une installation domotique, un
banc de test ou un pupitre de conférence se construisent avec le même outil, sans rien traîner de
ce qui ne les concerne pas.

Ce guide s'adresse à quelqu'un qui ouvre padloom2 pour la première fois. Il explique chaque notion
avant de s'en servir. Pour écrire du Python dans un bloc ou une macro, la référence complète est
dans [pl.md](pl.md) — elle commence elle aussi par les notions, tu peux la lire dans la foulée.

> Ce guide est consultable dans padloom2 : entrée **Aide** de la navigation, avec un sommaire.
> Pour installer padloom2, voir [§2](#2-premiers-pas) ; pour le déploiement, deploy.md ; pour la liste des adresses
> de l'API, [api.md](api.md).

---

## Sommaire

1. [Les notions](#1-les-notions) — le vocabulaire, à lire une fois
2. [Premiers pas](#2-premiers-pas) — une surface qui marche, de bout en bout
3. [Les projets](#3-les-projets)
4. [Les périphériques](#4-les-périphériques)
5. [Les vues et les widgets](#5-les-vues-et-les-widgets)
6. [L'éditeur de blocs](#6-léditeur-de-blocs)
7. [Le catalogue de blocs](#7-le-catalogue-de-blocs)
8. [Les contrôleurs physiques : MIDI, OSC, retour LED](#8-les-contrôleurs-physiques--midi-osc-retour-led)
9. [Le Player](#9-le-player)
10. [Le son](#10-le-son)
11. [La lumière](#11-la-lumière)
12. [L'écran de projection](#12-lécran-de-projection)
13. [Les séquences](#13-les-séquences)
14. [Les macros](#14-les-macros)
15. [Quand ça ne marche pas](#15-quand-ça-ne-marche-pas)
16. [Recettes](#16-recettes)

---

## 1. Les notions

Huit mots à connaître. Ils reviennent partout dans les pages suivantes, et dans l'interface.

### Un projet

Tout ce qui concerne une installation : ses écrans, ses appareils, ses objets. Tu peux en avoir
plusieurs et basculer de l'un à l'autre depuis la barre du haut. Un spectacle, une salle de
réunion et un banc de test sont trois projets qui ne se voient pas entre eux.

Ce que tu crées — une vue, un périphérique, un projecteur — est rattaché au projet actif.

### Un périphérique

Un appareil ou une destination : un univers DMX, un port MIDI, une cible OSC. Tu le décris **une
fois**, dans *Déclarer → Périphériques*, et tous les blocs qui en ont besoin le réutilisent. Plus
besoin de retaper une adresse IP ou un nom de port sur chaque bouton.

Un périphérique n'est pas forcément une sortie : un contrôleur MIDI est surtout une **entrée**.

### Une vue

Un écran : une grille de boutons, de faders et d'afficheurs. C'est ce qu'on ouvre en plein écran
pour s'en servir. Une installation a souvent plusieurs vues — « Lumière », « Son », « Réglages » —
et un bouton peut faire passer de l'une à l'autre.

### Un widget

Un élément posé dans une vue : un bouton, un fader, un potentiomètre, une étiquette, une horloge,
un afficheur de projecteur. La liste dépend de ce qui est installé chez toi ; la palette de
l'éditeur de vue te la montre.

Chaque widget a **son apparence** (son libellé, sa couleur) et **sa position** dans la grille. Le texte
d'un pad s'adapte à sa couleur : sombre sur un fond clair, clair sur un fond foncé. Un widget
porte aussi un numéro, affiché dessus dans l'éditeur, qui sert à le désigner depuis certains
blocs.

### Un flow, des blocs, des sorties

Derrière chaque widget il y a un **flow** : le petit schéma qui dit ce qui se passe quand on
l'actionne. Tu le construis en reliant des cases entre elles.

- un **bloc** est une case qui fait une chose : attendre, envoyer du DMX, jouer un son, tester une
  condition. Chaque bloc a ses **réglages** — pour « Attendre », combien de secondes ;
- une **sortie** est un point de départ sur le bord droit d'un bloc. La plupart n'en ont qu'une et
  la suite part de là. Un bloc **Condition** en a deux, `true` et `false` : ce qui est branché sur
  `true` ne s'exécute que si la condition est vraie. Un bloc de lecture audio en a une qui part au
  début du morceau et une autre à la fin ;
- le flow commence toujours par un bloc **Déclencheur**.

Deux branches qui partent de la même sortie s'exécutent **en même temps**, pas l'une après
l'autre : deux attentes de 2 et 5 secondes posées côte à côte durent 5 secondes en tout.

### Un déclencheur

Ce qui met un flow en route :

- un **appui** sur le widget, à l'écran ou dans le Player ;
- un **bouton physique** d'un contrôleur MIDI qu'on a lié au widget ;
- un **message OSC** reçu sur une adresse ;
- un **autre flow**, ou une **séquence**.

Un widget peut en porter plusieurs à la fois, de types différents.

### Le Player

La vue ouverte en plein écran, sans navigation : l'écran qu'on a devant soi pendant le spectacle.
Plusieurs écrans peuvent afficher la même vue en même temps, et ce qu'un bloc pousse — une
couleur, une valeur de fader, un vumètre — y arrive en direct.

### Les objets que tu déclares

Certaines choses se décrivent une fois et se réutilisent partout : un **projecteur**, une
**mémoire** de lumière, une **séquence**, un **groupe de lecture** audio, un **objet connecté**.
Elles vivent dans le menu *Déclarer*, et ce sont les packs installés qui décident lesquelles
existent.

### Un pack

Un ensemble qui apporte une famille de choses : `dmx` apporte les projecteurs, les mémoires et les
blocs de lumière ; `audio` la lecture de son ; `projection` les images, les vidéos, la caméra et les surtitres sur un vidéoprojecteur ; `midi` les contrôleurs ; `osc` le dialogue avec
d'autres logiciels ; `scheduler` les horaires ; `sauvegarde` les copies de sécurité ; `sequences` les
timelines ; `simu` le simulateur lumière en 3D ; `verrou` le verrou de spectacle ; `signaux` les signaux et les messages avec les coulisses ; `verification` la vérification avant de jouer ; `exemples` le projet d'exemple. Le pack `base` est là dans toute installation.

Ce qu'il faut en retenir : **la liste des blocs, des widgets et des types d'objets dépend des
packs installés.** Si une brique décrite ici n'apparaît pas chez toi, c'est que son pack n'y est
pas.

**Chaque projet choisit les packs qu'il montre** : page *Projets* → bouton **Packs**. Décocher
« Lumière » sur un projet de domotique retire Projecteurs, Modèles de projecteur et Mémoires du
menu, et leurs blocs et widgets des palettes. Attention, ça **masque sans éteindre** : ce qui est
déjà construit continue de fonctionner, donc décocher une case ne peut rien casser.

### Où tout ça se range

Deux menus et deux entrées :

| | |
|---|---|
| **Construire** | Vues · Modèles de vue · Bibliothèque de blocs · Macros, puis ce que les packs y ajoutent — Simulateur |
| **Déclarer** | Périphériques, puis ce que les packs ajoutent — Projecteurs, Modèles de projecteur, Mémoires, Objets connectés, Projection, Salles, Séquences, Sortie audio, Surtitres, Table lumière, Vérifier avant le spectacle, Verrou de spectacle |
| **Projets** | changer de projet, exporter, importer |
| **Aide** | ce guide, et la référence pour écrire du code |

Ce qu'on **construit** d'un côté, ce qu'on **déclare** de l'autre : le menu *Déclarer* ne contient
que des choses qu'on décrit une fois et qu'on réutilise ensuite.

---

## 2. Premiers pas

### Installer padloom2

Télécharge le fichier de ton système sur https://padloom.fr/#installer et ouvre-le :

| Système | Fichier | Ce qu'il faut faire |
|---|---|---|
| Mac Apple Silicon (puce M1 et suivantes) | `.dmg` | glisse padloom2 dans *Applications* |
| Mac Intel | `.dmg` | pareil |
| Windows 10 ou 11 | `.msi` | double-clic, puis suis l'installation |
| Linux (Ubuntu, Debian) | `.deb` | double-clic, ou `sudo apt install ./padloom2-linux-amd64.deb` |

Pour savoir quel Mac tu as : menu Pomme → *À propos de ce Mac*. « Puce » veut dire Apple Silicon,
« Processeur Intel » veut dire Intel.

**La première ouverture est bloquée, c'est normal.** padloom2 n'est pas signé par un éditeur
payant, alors ton système te prévient une fois :

- **macOS** refuse de l'ouvrir. Ferme le message, puis *Réglages Système → Confidentialité et
  sécurité*, tout en bas : **Ouvrir quand même**.
- **Windows** affiche « Windows a protégé votre ordinateur ». Clique sur *Informations
  complémentaires*, puis **Exécuter quand même**.

Ensuite, padloom2 ne s'ouvre pas dans une fenêtre : il tourne en **icône dans la barre des menus**
(sous Windows, dans la zone de notification, près de l'horloge). Son menu :

| Entrée | Ce qu'elle fait |
|---|---|
| **Ouvrir padloom2** | ouvre la régie dans ton navigateur |
| l'adresse réseau | celle à taper sur ta tablette ou ton téléphone, sur le même réseau |
| **Quitter** | arrête padloom2 ; les tablettes perdent la régie |

L'adresse finit par `:8000`. Si une autre application occupe déjà ce numéro, padloom2 prend le
suivant libre (`:8001`, `:8002`…) et **le garde** aux lancements suivants : l'adresse enregistrée
sur ta tablette reste bonne. Regarde l'adresse réseau dans le menu pour connaître la tienne.
Ouvrir padloom2 alors qu'il tourne déjà ouvre simplement la régie dans ton navigateur.

**Mettre à jour, c'est retélécharger** le fichier de la nouvelle version et l'installer par-dessus.
Tes vues, tes sons et tes blocs ne sont pas dans l'application mais dans un dossier à part : ils
restent, à la mise à jour comme à la désinstallation.

Tu préfères le terminal ? La même page donne deux commandes avec `uv`, qui font la même chose
(détails dans deploy.md).

### Suivre un tutoriel

Les [tutoriels](https://padloom.fr/tutoriels.html) du site mènent à un résultat geste par geste, avec des
images et une courte vidéo. Quatre tutoriels pour débuter montent une petite pièce, du premier projecteur à la
représentation : allumer un projecteur, créer des ambiances, lancer des sons, tout jouer au GO. Quatre autres
la mènent devant un public : patcher d'après un plan de feu, préparer la lumière dans le simulateur, brancher
un contrôleur MIDI, tenir la représentation. Les quatre derniers, avancés, éclairent un concert à la main,
projettent des images et des surtitres, calent la lumière sur une bande-son et apprennent à écrire ses
premiers scripts. Le premier prend 20 minutes. Un seul demande du matériel, celui du contrôleur.

### Regarder un exemple

Une installation neuve contient déjà un projet **Exemples**. Choisis-le dans le sélecteur de projet,
en haut à droite, puis ouvre la vue *Accueil* dans le Player : chaque bouton ouvre une régie prête à jouer,
par exemple une pièce de théâtre menée au GO, une fête dans une salle des fêtes, un pupitre où créer ses lumières ou un
mix de deux morceaux, et arrête la précédente. Il y en a une pour téléphone, et une pour la tablette du régisseur plateau, *Coulisses*, qui s'ouvre
sans rien arrêter.
Toutes s'essaient sans rien brancher : pour voir la lumière en 3D pendant que tu joues, ouvre
*Construire → Simulateur*, puis **Direct ↗**, à côté du Player.

Pour voir comment un bouton est fait, ouvre sa vue dans *Construire → Vues*, puis la page de blocs du
bouton. Modifie ce que tu veux : aucun ordre ne part sur le réseau, le projet d'exemple n'envoie qu'à
cet ordinateur. Les sons, eux, s'entendent. Si le projet ne te
sert plus, supprime-le dans *Projets* : il ne revient pas.

Une installation qui servait déjà avant cette nouveauté ne reçoit pas ce projet. Le détail est dans
[packs/exemples.md](packs/exemples.md). La page [Tutoriels](https://padloom.fr/tutoriels.html) du site montre
comment on se sert des régies *Théâtre*, *Concert*, *Son*, *Spectacle sur bande* et *Régie de poche* pendant une
représentation, en images et en vidéo.

### Une première surface

Une surface qui marche, en six étapes. L'exemple allume un projecteur, mais la démarche est la
même pour n'importe quoi.

**1. Déclare ce à quoi tu parles.** *Déclarer → Périphériques → + Ajouter*. Choisis le type (par
exemple « DMX Art-Net »), donne-lui un nom parlant — « Régie », pas « Device 1 » — et remplis sa
configuration.

**2. Crée une vue.** *Construire → Vues → + Nouvelle vue*. Un nom suffit.

**3. Pose un bouton.** Dans l'éditeur de vue, glisse un **Pad** depuis la palette. Le panneau de
droite règle son libellé et sa couleur ; les poignées changent sa taille.

**4. Dis-lui quoi faire.** Clique sur le bouton pour ouvrir sa page de blocs. Un bloc
**Déclencheur** y est déjà posé. Glisse un bloc **Régler des canaux DMX**, relie le Déclencheur à
ce bloc en tirant un trait entre leurs points de connexion, puis règle-le dans le panneau de
droite. Rien à enregistrer, c'est automatique.

**5. Essaie.** Clic droit sur un bloc → **Déclencher** exécute tout le flow immédiatement, sans
quitter l'éditeur. C'est le moyen le plus rapide de savoir si ça marche.

**6. Sers-t'en.** Reviens à la vue et ouvre le **Player**. C'est cet écran-là que tu gardes devant
toi.

Ensuite, pour piloter depuis un contrôleur physique plutôt qu'à l'écran : ouvre la page de blocs
du widget, panneau du bloc Déclencheur → **Apprendre**, et appuie sur le bouton voulu du
contrôleur. Voir [§8](#8-les-contrôleurs-physiques--midi-osc-retour-led).

---

## 3. Les projets

Page **Projets**. Un projet a juste un nom. Le sélecteur en haut de la navigation indique le
projet actif ; tout ce que tu crées lui est rattaché. Changer de projet ne recharge pas la page.

### Emporter un projet sur une autre machine

Préparer chez soi, jouer ailleurs. Le bouton **Exporter** télécharge un fichier
`.padloom2.zip` contenant tout le projet — vues, widgets et blocs, périphériques, objets déclarés
par les packs, le spectacle du simulateur lumière avec ses versions et ses images — **et les
fichiers** qu'ils utilisent : les sons, les images et les vidéos projetées. Avec de grosses vidéos, lis
d'abord [la limite à l'import](#emporter-un-projet-qui-a-des-vidéos).

Sur l'autre machine, **Importer un projet** crée un **nouveau** projet. Jamais d'écrasement : si
le nom existe déjà, le nouveau devient « … (import) ».

Après l'import, une liste **À vérifier** signale ce qui dépend de la machine :

- **Ports** — un port MIDI ou USB n'a pas le même nom d'un ordinateur à l'autre. L'import liste
  ceux qu'il ne trouve pas ici et propose, pour chacun, les ports présents sur cette machine (le
  plus proche est présélectionné) : choisis-en un et clique **Remplacer**. Tu peux aussi le faire
  plus tard dans *Périphériques*. Les liens vers les vues et les objets restent intacts, et le
  contrôleur se met à l'écoute tout de suite, sans redémarrage.
- **Fichiers** — les sons, les images et les vidéos que les blocs utilisent, copiés dans la bibliothèque de
  cette machine. Un fichier déjà présent et identique est réutilisé ; s'il existe avec un contenu
  différent, le nouveau est importé sous un autre nom. Le bilan de l'import compte les images avec
  les sons. Un fichier qu'un **script** nomme en entier (`pl.audio.play("orage.wav")`) part aussi, dans un bloc,
  une séquence, une macro ou le script de démarrage d'une vue. Mais si l'import a dû le renommer, le script
  garde l'ancien nom : corrige-le, le bilan de l'import te dit lequel et où. Sans cela, il jouerait
  le fichier qui portait déjà ce nom sur cet ordinateur. Les [corrections de volume](#mettre-les-sons-au-même-niveau) acceptées arrivent avec eux.
- **Blocs perso** — les blocs que tu as écrits toi-même et que le projet utilise voyagent dans
  l'archive (avec la commande `padloom2` : ceux enregistrés dans le dossier de données, y compris
  tes copies personnalisées de blocs de pack). Ce sont des fichiers **Python exécutés par le serveur** : l'import ne les installe
  jamais tout seul. Il te montre le code de chacun et un bouton **Installer** le copie après ta
  confirmation. Un bloc déjà installé à l'identique est laissé tel quel ; s'il existe ici dans une
  version **différente**, la tienne est gardée et l'import te le signale.
- **Scripts** qui désignent un widget par son numéro — les numéros changent à l'import, à
  vérifier.
- **Réglages vidés** — un pad qui visait un objet supprimé avant l'export (une mémoire, un projecteur)
  arrive avec ce champ vide : choisis-en un autre, ou retire le bloc.

Ne voyagent pas : les **bibliothèques globales** (modèles de vue, modèles de projecteur), qui ne
sont rattachées à aucun projet, et les fichiers désignés par un chemin complet. Un fichier dont un script
fabrique le nom au moment de jouer (`f"cue-{n}.wav"`) ne part pas non plus, et l'export ne peut pas le
signaler : copie-le à part, puis importe-le sous le même nom. Le mode aveugle,
les niveaux de submaster et les effets en cours ne sont pas des données de projet — ils ne vivent
que le temps que le serveur tourne.

### Les sauvegardes automatiques

Pack `sauvegarde`. Tout ce que tu construis est rangé dans un seul fichier, **la base**
(`padloom2.db`). padloom2 en fait une copie à chaque démarrage, puis une par jour tant qu'il
tourne, et garde les dix dernières. Si rien n'a changé depuis la dernière copie, il n'en fait pas de
nouvelle.

Les copies sont dans le dossier `sauvegardes`, dans le dossier de données :

| Système | Dossier de données |
|---|---|
| Mac | `~/Library/Application Support/padloom2` (dans le Finder : menu *Aller → Aller au dossier…*, et colle ce chemin) |
| Windows | `%APPDATA%\padloom2` (à coller dans la barre d'adresse de l'Explorateur) |
| Linux | `~/.local/share/padloom2` |

Leur nom donne la date et l'heure : `padloom2-2026-12-21-183000.db` date du 21 décembre 2026 à
18 h 30. Pour en garder une pour de bon, renomme-la (`padloom2-avant-tournee.db`) : padloom2
n'efface que celles qui portent encore leur nom d'origine.

**Ce qu'elles ne couvrent pas :**

- **les sons, les images et les vidéos importés** (dossier `audio`) et **les blocs que tu as écrits** (dossier `blocks`), qui
  sont des fichiers à part ;
- **une panne ou un vol de l'ordinateur** : les copies sont sur le même disque que la base. Avant
  une date importante, exporte aussi le projet et range le fichier ailleurs, sur une clé USB par
  exemple.

### Revenir à une sauvegarde

Une sauvegarde contient **tous les projets** : y revenir les ramène tous à la date de la copie, et
ce qui a été fait depuis n'y est plus. Pour une seule vue, regarde d'abord ses
[versions](#les-versions).

1. **Arrête padloom2** : icône de la barre des menus → *Quitter* (ou Ctrl+C dans le terminal si
   c'est de là que tu l'as lancé). Ne remplace jamais la base pendant qu'il tourne.
2. Ouvre le dossier de données (tableau ci-dessus).
3. **Renomme** `padloom2.db` en `padloom2-avant-retour.db`. Ne le supprime pas : c'est lui que tu
   remettras si tu t'es trompé de copie. S'il y a aussi un fichier `padloom2.db-journal`, renomme-le
   en `padloom2-avant-retour.db-journal`.
4. Dans `sauvegardes`, **copie** (sans la déplacer) celle que tu veux, colle-la dans le dossier de
   données et renomme cette copie `padloom2.db`.
5. **Relance padloom2** et vérifie tes projets. Une copie faite par une version plus ancienne de
   padloom2 est mise à niveau toute seule ; l'inverse ne marche pas, une copie faite par une version
   plus récente ne s'ouvre pas dans une ancienne.

Pour **récupérer un seul projet** sans perdre le reste : reviens à la sauvegarde, exporte ce projet,
arrête padloom2, remets `padloom2-avant-retour.db` à sa place sous le nom `padloom2.db`, relance et
importe le projet.

### Préparer un ordinateur de secours

Un second ordinateur, prêt avant la représentation, permet de finir le spectacle si le premier lâche.
padloom2 ne garde pas les deux à jour : le second reste tel que tu l'as laissé, et c'est toi qui passes de
l'un à l'autre.

**Le préparer.** Installe la **même version** de padloom2 sur les deux, de préférence avec le même système.
Puis choisis :

| | Copier le dossier de données | Exporter, puis importer le projet |
|---|---|---|
| Pour | un ordinateur qui ne sert qu'à ça | un ordinateur qui a déjà ses propres projets |
| Ce qui arrive | tout : les projets, tous les sons, images et vidéos, les modèles, tes blocs | ce que décrit [Emporter un projet](#emporter-un-projet-sur-une-autre-machine) |
| Ce qui était sur le second | est **remplacé** | reste |
| L'adresse d'une vue | garde son numéro | en change |

Pour copier le dossier de données :

1. **Quitte padloom2 sur les deux ordinateurs.**
2. Sur le second, renomme son dossier de données (tableau des [sauvegardes](#les-sauvegardes-automatiques))
   en `padloom2-avant`. Ne le supprime pas : tu pourras le remettre.
3. Copie celui du premier à la place, par une clé USB par exemple, sous le nom `padloom2`.
4. Relance. Si le premier était [verrouillé](#verrouiller-le-spectacle), le second l'est aussi : déverrouille-le
   pour finir les réglages.

Refais la copie après chaque changement : une vue corrigée sur le premier ne l'est pas sur le second.

**Régler ce qui dépend de l'ordinateur.** Avec les appareils branchés sur le second :

- **Périphériques** : choisis de nouveau le port de chaque contrôleur MIDI et de chaque boîtier DMX USB. Un
  boîtier Art-Net garde son adresse, à condition que le second ordinateur soit sur le même réseau ;
- **Sortie audio** : choisis-la dans *Déclarer → Sortie audio*, même si tu as copié le dossier de données : la
  carte son du second n'a sans doute pas le même nom. Chaque ordinateur garde ensuite son choix ;
- **Tablettes, écran de projection, téléphones des coulisses** : l'adresse n'est plus la même. Ouvre chaque page
  une fois avec l'adresse réseau du second, et garde-la en favori. Le calage de l'image et la caméra sont à
  refaire sur cette nouvelle adresse ;
- **Un logiciel qui envoie de l'OSC à padloom2** : note où changer l'adresse vers laquelle il envoie.

**L'essayer pour de vrai.** Quitte padloom2 sur le premier, ouvre
[Vérifier avant le spectacle](#vérifier-avant-le-spectacle) sur le second, puis joue le début : chaque projecteur,
un son, une image, chaque contrôleur.

> ⚠️ **Un seul des deux joue à la fois.** padloom2 renvoie la lumière sans arrêt : deux ordinateurs reliés au même
> boîtier Art-Net se la disputent. Pendant la représentation, garde le second allumé sans y toucher à un pad.

**Passer sur le second :**

1. Arrête padloom2 sur le premier, ou débranche-le du réseau s'il ne répond plus.
2. Branche sur le second les contrôleurs, le boîtier DMX USB et le câble de son. Regarde *Sortie audio*.
3. Ouvre les tablettes et l'écran de projection à la nouvelle adresse.
4. Rappelle d'abord une **mémoire complète**. Le second ne sait pas ce qui était allumé : il croit tout éteint, et
   ton premier geste éteint les canaux qu'il ne règle pas.
5. Reprends la conduite à la main : elle repart du début. Le chronomètre de représentation, les effets,
   les submasters et les sons en cours sont à relancer aussi.

Si *Déclarer → Table lumière* propose une lumière d'avant, regarde sa date : elle vient du jour de la copie, pas
de la soirée.

---

## 4. Les périphériques

*Déclarer → Périphériques.* Un périphérique par appareil ou par destination, réutilisé ensuite
partout.

**Les types disponibles viennent des packs installés.** Sans le pack `dmx`, il n'y a pas de type
« DMX Art-Net ». Ceux qui sont livrés :

| Type | Pack | Ce qu'on y règle |
|---|---|---|
| DMX Art-Net | `dmx` | l'adresse IP du boîtier (ou plusieurs, séparées par des virgules), l'univers |
| DMX USB | `dmx` | le port série, la vitesse |
| MIDI | `midi` | le port MIDI de la machine |
| OSC | `osc` | l'adresse et le port de la cible |
| Bridge Hue | `hue` | l'adresse du bridge et sa clé API, obtenue en l'appairant |

**Un univers Art-Net vers plusieurs boîtiers.** Écris plusieurs adresses dans le champ de l'hôte,
séparées par des virgules — par exemple `10.0.0.5, 127.0.0.1` pour la scène et un simulateur sur
la même machine. Chacune reçoit exactement les mêmes niveaux. Une fois un univers envoyé, padloom2
le renvoie chaque seconde même quand rien ne bouge : un récepteur qui n'entend plus rien depuis
plus d'une seconde peut en conclure que le signal est perdu.

Donne des noms parlants : c'est eux que tu verras dans les menus déroulants des blocs, et c'est
par le nom que l'import retrouve les correspondances d'un projet à l'autre.

Un contrôleur MIDI débranché puis rebranché pendant que le serveur tourne est redétecté tout seul,
en quelques secondes. Le plus sûr reste de le brancher **avant** de démarrer le serveur.

### Appairer et déclarer des lampes Hue

Sur le périphérique **Bridge Hue**, saisis son adresse puis clique **Appairer** juste après avoir
appuyé sur le bouton physique du bridge (il n'accorde la clé API que dans les secondes qui
suivent). La clé obtenue se range toute seule dans le champ *Clé API* — enregistre le
périphérique.

*Déclarer → Lampes Hue.* Après avoir créé le périphérique, tu déclares chaque lampe que tu veux
piloter. Le bouton **Parcourir le bridge**, une fois le bridge choisi, va lire en direct la liste
de ses lampes et te propose de cliquer dessus — nom et identifiant se remplissent tout seuls.

---

## 5. Les vues et les widgets

*Construire → Vues* : les vues du projet actif, en cartes, avec leur nombre de widgets.
**+ Nouvelle vue** demande un nom, et éventuellement un **modèle** de départ (voir plus bas).

### La grille, ou la vue libre

Une vue se range de deux façons, au choix du menu **Vue** en haut de l'éditeur.

**Grille** — chaque widget occupe une ou plusieurs cases et se redimensionne à la poignée. Les
réglages — combien de colonnes, combien de lignes, la taille d'une case, l'espace entre deux —
se changent depuis l'éditeur. Deux widgets ne peuvent pas se chevaucher : c'est ce qui rend une
grille sûre pour un pupitre où l'on appuie vite, sans jamais rater un bouton.

**Libre** — une surface en pixels, dont tu règles la largeur et la hauteur. Tu poses chaque
widget où tu veux, tu le déplaces en le prenant à la souris, tu le redimensionnes par la
poignée en bas à droite. **Les widgets ont le droit de se chevaucher**, ce que la grille
interdit. C'est le mode qui convient à un plan de scène, où les projecteurs ne sont pas alignés
et où les faisceaux se croisent.

En mode libre, **le dernier widget posé passe devant**. Un widget qui n'a aucune interaction —
un faisceau, un panneau, une étiquette — laisse passer les clics : tu peux appuyer sur un pad
même si un faisceau le traverse.

Basculer d'un mode à l'autre **convertit les positions** au lieu de les perdre : une case
devient des pixels, et inversement. Un aller-retour te rend la même vue, à l'arrondi près.

### La palette

Rangée **par pack**, avec une recherche. Ce qui est livré :

**Pour tout** — pack `base`, présent dans toute installation

| Widget | Ce qu'il fait |
|---|---|
| Pad | bouton : déclenche à l'appui, et éventuellement au relâchement |
| Pad (appui long) | bouton qui ne part que si on le garde appuyé, deux secondes par exemple ([quand s'en servir](#protéger-un-pad-dun-appui-involontaire)) |
| Fader | une valeur continue, en glissière |
| Fader (au relâchement) | une valeur continue, en glissière — n'envoie qu'au relâchement du geste, pas pendant |
| Knob | une valeur continue, en molette |
| XY | une position en deux dimensions, d'un seul geste |
| Couleur | un sélecteur de couleur |
| Étiquette | du texte fixe |
| Texte | un champ de texte modifiable en direct |
| Horloge | affiche l'heure, et déclenche son flow à une heure précise |
| Minuteur | compte à rebours ou chronomètre, déclenche à zéro |
| Chronomètre de représentation | depuis combien de temps le spectacle dure, le même temps sur tous les écrans |
| Liste à cocher | une liste de cases à cocher |
| Conduite | la liste des passages du spectacle, qui suit tes pads : passage en cours, passages joués, et la note qui dit quand lancer la suite |
| Conduite avec GO | la même liste, avec un gros bouton **GO** qui lance le pad du passage suivant |
| Clavier | lance les pads de la vue avec les touches de l'ordinateur ou une télécommande de présentation |
| Panneau | un cadre décoratif, sans interaction — pour séparer des zones |
| Page web | intègre une page dans la vue |

**Apportés par un pack**

| Widget | Pack | Ce qu'il fait |
|---|---|---|
| Projecteur | `dmx` | affiche la couleur réelle d'un projecteur, en direct |
| Faisceau (de face) | `dmx` | le faisceau d'un projecteur vu de face, en direct |
| Tache au sol (de dessus) | `dmx` | la tache qu'un projecteur fait au sol, vue de dessus |
| Lecteur audio | `audio` | forme d'onde, minutage, déplacement à la souris — affiche **la lecture en cours**, pas forcément celle qu'il a lancée |
| Liste de sons | `audio` | les sons d'un dossier : en toucher un le choisit, pour le jouer ou le préparer ([comment faire](#choisir-un-son-en-jouant)) |
| Vumètre | `audio` | le niveau sonore d'un groupe de lecture, en direct |
| Spectre | `audio` | le niveau par bandes de fréquences, en direct — de 1 à 30 colonnes, au choix |
| Case de spectre | `audio` | une case d'un spectre en barres : s'allume quand sa colonne atteint son palier — à l'écran **et** sur le contrôleur |
| Écran du public | `projection` | ce qui est projeté, et ce qui ne va pas : aucun écran ouvert, son coupé, fichier illisible, caméra absente — relu toutes les 2 secondes |
| Surtitres | `projection` | le surtitre que le public lit, celui que donnera le prochain appui, et la place dans la liste |
| Signal | `signaux` | prévient un poste des coulisses, « Prépare-toi » puis « Top », et montre la réponse ([comment faire](#prévenir-les-coulisses-sans-parler)) |
| Messages | `signaux` | quatre messages tout prêts entre deux écrans, dans les deux sens, et vers les téléphones des coulisses : qui l'envoie, depuis quand, et s'il a été vu ([comment faire](#échanger-des-messages-avec-les-coulisses)) |
| Moniteur de séquence | `sequences` | les pistes, les blocs et la tête de lecture d'une séquence qui tourne |
| Pad de séquence | `sequences` | un pad qui s'allume tant que **sa** séquence joue (orange en pause), avec une barre de progression en bas ; ses blocs font ce que tu veux, comme un pad |

Le Minuteur et la Liste à cocher ne gardent pas leur état : recharger la page les remet à zéro. Le
Chronomètre de représentation, lui, le garde.

### Quand le réseau coupe

Wifi perdu un instant, tablette rallumée, padloom2 redémarré : la page du Player se relie toute seule, en
quelques secondes, et relit l'état de la lumière et des séquences. Tu n'as pas à la recharger.

- Un pad touché pendant la coupure ne répond pas. Selon la panne, un message rouge le dit, ou l'ordre part en
  retard, au retour du réseau : regarde ce qui se passe avant de le toucher de nouveau.
- Le script de démarrage de la vue n'est pas relancé, pour ne pas ramener la vue à son début en plein
  spectacle. Il l'est si padloom2 a redémarré, ou si tu recharges la page et que cette vue n'est ouverte sur
  aucun autre écran.
- Une couleur donnée à un pad pendant la coupure n'est pas rattrapée : elle revient au prochain changement.

### Chronométrer la représentation

Le **Chronomètre de représentation** dit depuis combien de temps le spectacle dure. Son seul réglage est
son libellé.

| Ce que tu fais | Ce qui se passe |
|---|---|
| **▶ Démarrer** | le temps part de zéro |
| **■ Arrêter** | le temps s'arrête et passe en orange |
| **▶ Reprendre** | il repart d'où il en était : la durée de l'arrêt n'est pas comptée |
| **↺**, gardé appuyé **deux secondes** | il revient à zéro. Ce bouton n'apparaît que chronomètre arrêté |

- **Il y a un chronomètre par projet.** Pose le widget dans plusieurs vues, ou ouvre la même vue sur une
  tablette : le temps est le même partout. L'arrêter sur un écran l'arrête sur tous, en deux secondes au plus.
- **Il continue sans toi** : page rechargée, vue changée, onglet en arrière-plan, padloom2 relancé. Le temps
  pendant lequel padloom2 était éteint est compté aussi.
- Il garde donc le temps de la veille tant que personne ne le remet à zéro : fais-le avant d'ouvrir la salle.
- Il marche quand le [spectacle est verrouillé](#verrouiller-le-spectacle).
- « padloom2 ne répond pas » : le temps affiché continue d'avancer, mais les boutons n'ont plus d'effet
  jusqu'au retour de la liaison.
- L'heure de la tablette n'a pas d'importance. Celle de l'ordinateur où tourne padloom2, si : la changer
  pendant la représentation décale le temps d'autant.

Dans un petit widget, les boutons n'ont que leur symbole. Pour un compte à rebours, un entracte par
exemple, prends le **Minuteur**.

### Suivre le spectacle avec une conduite

Un spectacle de danse, un concert : un pad par musique, que tu lances à tour de rôle. Le widget
**Conduite** affiche la liste des passages et se coche tout seul quand tu touches tes pads. Il ne
lance rien lui-même.

**Préparer la liste**

1. Pose une **Conduite** dans **la même vue que tes pads** et sélectionne-la. Pour un autre écran, vois plus bas.
2. Dans le panneau de droite, **Modifier les passages**, puis **Reprendre les pads de la vue** :
   une ligne par pad, de haut en bas et de gauche à droite.
3. Remets les lignes dans l'ordre du spectacle avec **↑** et **↓**, retire celles de trop avec **×**.
4. Sur chaque ligne, écris si tu veux **quand lancer la suite** : « Attendre la fin des
   applaudissements ».

Sans titre, une ligne porte le libellé de son pad. **+ Ajouter une ligne** sert à ce qui n'a pas de
pad, comme un entracte.

**Pendant le spectacle**

| Ce que tu fais | Ce que montre la conduite |
|---|---|
| tu touches un pad, à l'écran ou sur le contrôleur | son passage est **en cours**, le précédent est coché, et la note du passage en cours s'affiche en grand |
| tu reviens à un passage d'avant | il redevient en cours ; ce qui a été joué reste coché |
| tu sautes un passage | sa ligne reste décochée : l'oubli se voit |
| tu retouches le pad en cours (pause, reprise) | rien ne change |
| tu touches un pad absent de la liste | rien ne change |
| tu coches ou décoches une ligne à la main | seule la liste change, aucun son ni lumière ne part |
| **Repartir du début** | tout est décoché |

Un même pad peut servir à deux passages, pour une reprise : la conduite prend le prochain de la
liste.

- La conduite ne suit que lorsqu'elle est affichée : un pad touché pendant qu'une autre vue est à
  l'écran n'est pas noté.
- Où tu en es est gardé si tu recharges la page, mais sur cet écran seulement. Sur une tablette
  ouverte en cours de spectacle, la liste part de zéro.

**La suivre sur un second écran**

Le régisseur plateau, à côté de la scène, veut savoir où en est la pièce sans pouvoir la lancer.

1. Crée une vue pour son écran et poses-y une **Conduite**.
2. Dans **Suivre une autre conduite**, choisis celle de ta régie, avec ou sans GO. La liste montre la vue, puis
   le libellé : « Régie — Conduite ».

Elle affiche les mêmes passages et avance avec les pads de la régie. Les passages se modifient dans la conduite
suivie, pas ici.

- **Ouvre l'écran avant le début.** Ouvert en cours de pièce, il ne montre aucun passage en cours : la liste se
  place au prochain pad lancé par la régie, et les passages d'avant restent décochés. Coche-les à la main.
- **Repartir du début** et les coches faites à la main ne valent que pour l'écran où tu les touches.
- « Conduite suivie illisible » : elle a été supprimée, ou padloom2 ne répond pas.

La vue d'exemple *Coulisses* est faite ainsi ([la fiche](packs/exemples.md)).

**Garder une feuille de secours**

Si l'écran s'éteint, la suite du spectacle reste sur le papier. Dans l'éditeur de vue, sélectionne la
conduite, puis **Modifier les passages → Imprimer**. La fenêtre d'impression de ton navigateur
s'ouvre : choisis l'imprimante, ou « Enregistrer au format PDF » pour garder un fichier.

La feuille est en noir sur blanc : numéro, titre, pad, et quand lancer la suite. Une longue liste
prend plusieurs pages ; le nom de la conduite, la vue, le projet et la date sont repris en haut de
chacune.

- Le numéro après le nom du pad (« #12 ») est celui de l'éditeur de vue.
- « Pad #12 introuvable » : ce pad a été supprimé de la vue depuis. Choisis-en un autre avant
  d'imprimer.
- La feuille montre la liste au moment où tu l'imprimes. Si tu changes l'ordre, réimprime-la.
- Il n'y a pas de bouton **Imprimer** dans le Player : la fenêtre d'impression y bloquerait tes pads.

### Dérouler le spectacle avec un bouton GO

Quand tout se joue toujours dans le même ordre, un seul bouton peut suffire : à chaque appui, le
passage suivant part. Tes yeux restent sur la scène, tu n'as plus de pad à chercher. C'est le rôle du
widget **Conduite avec GO**.

La liste se prépare comme celle de la **Conduite** (voir plus haut) : pose le widget dans **la même vue
que tes pads**, puis **Modifier les passages**. Chaque passage reste un pad ; GO le lance comme si tu
le touchais.

Le bouton affiche le nom du passage qu'il va lancer, et sa ligne porte la mention **suivant**.

| Ce que tu fais | Ce qui se passe |
|---|---|
| tu appuies sur **GO** | le pad du passage suivant part, le passage d'avant est coché |
| tu touches un pad toi-même, à l'écran ou sur le contrôleur | il part, la liste se place dessus, et GO repart de là |
| tu appuies deux fois en moins d'une demi-seconde | le second appui est ignoré |
| une ligne n'a pas de pad (« Entracte ») | GO passe au passage d'après et la coche |
| une ligne indique **pad introuvable** | son pad a été supprimé : GO la saute, elle reste décochée |
| le serveur ne répond pas | un message rouge le dit, la liste ne bouge pas, et GO relancera le même passage |
| le dernier passage est lancé | GO se grise : **Fin de la liste** |
| tu touches **Repartir du début**, en haut | tout est décoché, rien ne part |

- **Tu peux mélanger les deux.** GO pour ce qui est prévu, les pads pour l'imprévu : une page sautée,
  un son à relancer.
- **Deux passages de suite sur le même pad** : GO le lance deux fois. Si ce pad met sa musique en pause
  au second appui, c'est ce qui arrivera.
- **GO se touche à l'écran.** Il ne se lance pas depuis un bouton de contrôleur, ni avec le widget
  **Clavier**. Tes pads, eux, restent utilisables partout.
- Comme pour la Conduite, chaque écran retient où il en est, et ne suit les pads que lorsqu'il affiche
  la vue.

### Jouer les pads au clavier

Sans contrôleur MIDI, le clavier de l'ordinateur suffit pour lancer tes pads. Une télécommande de
présentation (le petit boîtier à deux boutons des conférenciers) marche aussi : l'ordinateur la prend
pour un clavier.

1. Pose un **Clavier** dans **la même vue que tes pads** et sélectionne-le.
2. Dans le panneau de droite, **Modifier les touches**, puis **+ Ajouter une touche** : appuie sur la
   touche, ou sur le bouton de la télécommande. **Échap** annule.
3. Choisis à côté le pad qu'elle lance.

Clique sur le nom d'une touche pour la remplacer. Une touche ne sert qu'une fois dans la liste ; un
même pad peut en avoir plusieurs.

**Une touche fait comme un clic de souris sur le pad** : elle le lance une fois, à l'appui.

| Ce que tu fais | Ce qui se passe |
|---|---|
| tu gardes la touche enfoncée | le pad part une seule fois |
| tu relâches la touche | rien, comme quand tu relâches la souris |
| tu écris dans un champ de texte de la vue | tu écris, aucun pad ne part |
| tu appuies avec **Ctrl**, **Cmd** ou **Alt** | c'est un raccourci du navigateur, aucun pad ne part |
| tu appuies sur **Espace**, une flèche ou **Page suivante** | si la touche est dans la liste, son pad part et la page ne défile pas |

- **La fenêtre du Player doit être active.** Si tu passes à un autre logiciel, les touches vont à cet
  autre logiciel. Pareil quand tu cliques dans une **Page web** posée dans la vue. Le widget l'écrit
  alors en rouge : clique dans la vue, à côté de la page web, et ça repart.
- **Les touches changent avec la vue.** Seul le Clavier de la vue affichée répond. Pour garder les
  mêmes touches partout, pose un Clavier dans chaque vue. Dans l'éditeur de vue, rien ne part.
- **Un flash qui dure tant qu'on appuie ne se joue pas au clavier.** Un pad réglé pour s'allumer à
  l'appui et s'éteindre au relâchement d'un bouton de contrôleur (Condition `v > 0`) prend la touche,
  comme le clic, pour un relâchement : il s'éteint, ou reste éteint.
- **Échap**, **Tab**, **Maj**, **Ctrl**, **Alt** et **Cmd** ne peuvent pas être choisies.
- Une touche absente de la liste garde son effet habituel : après un clic sur un pad, **Espace** le
  relance.

Avant le spectacle, essaie chaque bouton de la télécommande : selon les modèles, ils envoient des
flèches ou *Page suivante* et *Page précédente*.

### Protéger un pad d'un appui involontaire

Un doigt qui effleure la tablette, et c'est le noir en pleine scène. Pour les gestes qu'on ne veut jamais
lancer par erreur (le noir, *Panic*, un GO isolé), pose un **Pad (appui long)** à la place d'un pad
ordinaire. Ses blocs se règlent de la même façon.

Dans le panneau de droite, **Garder appuyé (secondes)** : de 0,5 à 10, deux secondes au départ.

Pendant l'appui, un anneau fait le tour du pad et un décompte s'affiche. Le pad part à zéro, une seule
fois, même si tu continues d'appuyer. Au clavier, sélectionne-le avec **Tab**, puis garde **Espace** ou
**Entrée** enfoncée.

| Ce que tu fais | Ce qui se passe |
|---|---|
| tu relâches avant la fin | rien ne part, le pad affiche **Relâché trop tôt** |
| ton doigt glisse hors du pad, même s'il y revient | rien ne part |
| un autre doigt ou une autre touche appuie, n'importe où sur l'écran | rien ne part |
| un doigt est déjà posé ailleurs, sur un fader par exemple | l'appui ne compte pas : **Un seul doigt** |
| la vue change ou est modifiée, tu passes à une autre fenêtre, l'écran se met en veille | rien ne part |
| la liaison avec padloom2 est coupée à la fin de l'appui | rien ne part, même quand elle revient : **Pas de réponse : rien n'est parti** |

**Envoyé** veut dire que padloom2 répondait et que l'ordre est parti. Comme pour tout autre pad, le contour
du pad clignote quand padloom2 l'a reçu.

> ⚠️ **L'appui long ne vaut qu'à l'écran.** Un bouton de contrôleur MIDI ou un message OSC lié à ce pad le lance
> **tout de suite, même d'un appui bref**. Un bloc *Déclencher un widget* et une séquence aussi. Pour qu'il
> reste protégé, ne lui associe pas de contrôleur. Si tu lui as lié un bouton MIDI, l'éditeur de vue le
> rappelle sur le pad ; pour l'OSC, il n'affiche rien.

- Une **Conduite**, une **Conduite avec GO** et un **Clavier** ne le proposent pas dans leur liste de pads : ils le
  lanceraient sans attendre.
- Il marche quand le [verrou de spectacle](#verrouiller-le-spectacle) est mis.
- Garde un pad ordinaire pour ce qui doit partir sans délai, un arrêt d'urgence par exemple.

### Prévisualiser un plateau

Tu peux préparer une conduite sans avoir le matériel sous la main. Patche tes projecteurs avec
les adresses que tu penses utiliser, programme normalement : la sortie est mémorisée même si
rien n'est branché au bout. Fais-toi ensuite une vue qui montre ce que ça donne.

1. Pose d'abord un **Panneau** sur toute la zone, avec `#000000` en fond. Pose-le en premier :
   les faisceaux s'ajoutent à ce qui est derrière eux.
2. Pose un **Faisceau (de face)** ou une **Tache au sol (de dessus)** par projecteur, à
   l'endroit où il se trouve dans la salle. Choisis son projecteur dans le panneau de droite.
3. Pour un Faisceau, règle son **angle** : 0 vers le bas pour une face ou une perche, 180 vers
   le haut pour un contre, 90 à droite, 270 à gauche. Tout ce qui est entre deux donne une
   diagonale — 35 pour une face en biais, 200 pour un contre qui remonte de côté.
4. Ouvre le **Player**.

Trois choses à savoir :

- **La boîte du widget est le faisceau.** Le projecteur est au milieu de son bord haut : la
  hauteur donne la portée, la largeur l'ouverture. Une case de large, c'est une découpe ; cinq
  cases, c'est un wash. Il n'y a pas de réglage pour ça — tu l'étires à la souris.
- **Un faisceau incliné sort de sa case, et c'est normal** : il pivote autour du projecteur,
  comme un vrai. Pose le widget à l'endroit du projecteur et laisse le faisceau traverser.
- **Deux faisceaux qui se croisent s'additionnent**, comme de la vraie lumière : un rouge et un
  vert qui se recouvrent donnent du jaune à l'endroit du croisement.

Dans l'éditeur de vue, les faisceaux restent visibles en veilleuse même quand les projecteurs
sont éteints, pour que tu puisses les placer. Dans le Player, éteint veut dire invisible.

Les projecteurs mobiles ne sont pas encore prévus : le faisceau ne bouge pas.

### Modifier, supprimer, revenir en arrière

Sélectionne un widget : le panneau de droite règle son apparence. **Supprimer ce widget**, en bas
du panneau, le retire avec son flow (confirmation demandée).

**Annuler / rétablir** — les boutons **↶** et **↷** en haut de l'éditeur, ou **Ctrl+Z** /
**Ctrl+Maj+Z** (⌘ sur Mac). Ils défont l'ajout, le déplacement, le redimensionnement, les réglages
d'un widget et ceux de la grille. Annuler une **suppression** recrée le widget à l'identique, son
numéro, ses blocs et ses déclencheurs compris.

L'historique ne dure que le temps de la page : il est vidé quand tu quittes l'éditeur. L'éditeur de
blocs a le sien, à part.

### Copier et coller un widget

Sélectionne un widget et **⌘C** (Ctrl+C), ou clic droit dessus → **Copier**. Puis **⌘V**, ou clic
droit sur une case vide → **Coller**.

La copie emporte tout : l'apparence, **les blocs** et les liaisons au contrôleur. Il ne reste qu'à
changer ce qui diffère, par exemple le libellé et la mémoire rappelée.

| Où ça colle | |
|---|---|
| **⌘V** sans case choisie | sur la première case libre, en lisant la grille de gauche à droite |
| sur une case vide sélectionnée | à cette case |
| sur plusieurs cases vides | une copie dans chacune : **⌘clic** ajoute une case, **Maj+clic** prend un rectangle |
| en vue libre | au point du clic droit, à la taille d'origine |

Une case occupée, ou trop petite pour la taille du widget, est sautée. **↶** retire tout le collage
d'un coup.

> **Une copie répond au même bouton que l'original.** Si le widget est lié à un bouton de ton
> contrôleur, la copie l'est aussi : un appui déclenche les deux. Change ou retire la liaison de la
> copie.

### Les versions

Le bouton **Versions** enregistre un point de restauration nommé — « avant refonte » — avec tous
les widgets, leurs blocs, leurs déclencheurs et la grille. **Restaurer** remet la vue dans cet
état, et l'état d'avant la restauration est gardé automatiquement comme une nouvelle version : tu
peux donc revenir en arrière. Les versions disparaissent avec la vue.

### Les modèles de vue

Une vue peut être marquée **modèle** (page *Modèles de vue*). Elle devient une bibliothèque
globale, indépendante de tout projet, et **+ Nouvelle vue** propose de partir d'elle.

La vue est alors dupliquée — widgets et blocs compris — dans le projet actif, et chaque référence
à un périphérique, à un objet de pack ou à une autre vue est réécrite vers l'équivalent du projet
d'arrivée, retrouvé **par son nom**. Si aucune correspondance n'existe, le champ est vidé et un
avertissement s'affiche, plutôt que de garder un lien mort.

C'est surtout utile pour les dispositions complètes de contrôleurs physiques : un modèle pose tous
les boutons avec leurs liaisons réelles, prêt à dupliquer dans n'importe quel projet.

---

## 6. L'éditeur de blocs

Clique sur un widget pour ouvrir sa page de blocs : un canevas où tu relies le **Déclencheur** —
déjà posé, et adapté au widget : appui et relâchement pour un pad, changement de valeur pour un
fader — à une suite de blocs.

| Geste | |
|---|---|
| poser un bloc | glisse-le depuis la palette, ou clic droit sur le canevas |
| relier deux blocs | tire un trait entre leurs points de connexion |
| tester | clic droit sur un bloc → **Déclencher** exécute tout le flow |
| voir le code d'un bloc | double-clic sur le bloc : son code Python s'affiche en lecture seule |
| supprimer | clic droit sur un bloc → **Supprimer** |
| annuler, rétablir | **↶** et **↷** en haut, ou **Ctrl+Z** / **Ctrl+Maj+Z** (⌘ sur Mac) |
| enregistrer | rien à faire, c'est automatique |

Un bloc peut avoir plusieurs sorties et alimenter plusieurs blocs en parallèle. Le Déclencheur ne
peut pas être supprimé s'il est le seul du canevas : un flow a toujours au moins un point d'entrée.

Le bloc **Script Python**, et tout champ de code, s'écrit dans un éditeur avec coloration et
autocomplétion. **⤢ Agrandir** ouvre le même code dans une fenêtre plus large ; les deux restent
synchronisés.

### Annuler et rétablir dans les blocs

**↶** défait l'ajout, le déplacement, la suppression d'un bloc, ses réglages et ses liens ; **↷** les
remet. Laisse la souris sur un bouton pour lire ce qu'il va défaire ou refaire.

- Un glissé, ou une frappe continue dans un réglage, compte pour une seule étape. Un bloc supprimé
  revient avec ses liens.
- L'état annulé est enregistré tout de suite : le pad joue ce que tu vois.
- **Pendant que tu tapes** dans un champ ou dans du code, **Ctrl+Z** défait ta frappe, dans ce champ
  seulement. Pour revenir plus loin, prends le bouton **↶**, ou clique d'abord sur le canevas.
- La liaison avec un bouton MIDI, réglée sur le Déclencheur, n'est pas concernée : change-la ou
  retire-la à la main.
- L'historique garde les cent dernières étapes. Il est vidé quand tu quittes la page ou la recharges.
- Si l'enregistrement est refusé, par exemple spectacle verrouillé, le message s'affiche en rouge et
  l'écran revient à ce qui est enregistré.

### La valeur du geste

Un fader poussé à mi-course, un pad enfoncé à fond : le flow reçoit cette valeur sous le nom
**`v`**, entre 0 et 1. Un widget XY donne `x` et `y`, une liste donne `index`.

Tu t'en sers à trois endroits :

- dans une **Condition** : `v > 0` distingue l'appui du relâchement ;
- dans un champ de bloc qui propose « ou `$v` » : la valeur du geste part directement dans le
  message ;
- dans un **Script Python** : `ctx['v']`.

---

## 7. Le catalogue de blocs

La palette est rangée **par pack**. Les blocs marqués d'un fondu prennent une durée en secondes :
0 = instantané.

**Pour tout** — pack `base`

| Bloc | Réglages | Sorties |
|---|---|---|
| Condition | une expression, par exemple `v > 0` | `true`, `false` |
| Script Python | du code — voir [pl.md](pl.md) | `default` |
| Delay | des secondes d'attente — annulé par un Panic | `default` |
| Étape suivante (GO) | le nom d'une liste (partagé entre plusieurs pads), le nombre d'étapes (8 maximum), ce qui se passe après la dernière | `1` à `8` |
| Remettre à zéro une liste d'étapes | le nom de la liste à remettre à zéro | `default` |
| Ignorer un double appui | une durée en secondes — le premier appui passe, ceux qui le suivent de trop près sont ignorés ; [quand s'en servir](#éviter-quun-double-appui-relance-tout) | `passed`, `ignored` |
| Reprise douce d'un fader | — ; retient un fader physique tant qu'il n'a pas rejoint la valeur en place ; [quand s'en servir](#éviter-quun-fader-fasse-sauter-la-lumière) | `passed`, `held` |
| Selon l'origine | — | `http`, `midi`, `osc`, `schedule`, `autre` |
| Basculer état | une clé (nom libre) — un oui/non propre au widget | `on`, `off` |
| Couleur du widget | une couleur — poussée à l'écran, oubliée au rechargement | `default` |
| Couleur du pad + LED physique | une couleur, et le widget visé (vide = celui dont le flow tourne) — allume l'écran **et** le bouton du contrôleur | `default` |
| Commande widget | une commande et ses paramètres — voir plus bas | `default` |
| Changer de vue | la vue à afficher | `success`, `error` |
| Déclencher un widget | le widget visé, dans n'importe quelle vue du projet — son flow tourne comme si on l'avait touché ; **Valeur** (facultative, 0 à 1) : comme si on avait mis ce fader à cette valeur, et le fader bouge à l'écran | `default` |
| Appel HTTP | la méthode, l'adresse, et un **contenu** facultatif, par exemple `{"on": true}` ([commander une ampoule ou une prise](#commander-une-ampoule-ou-une-prise-connectée)) | `success`, `error` |
| Panic (tout couper) | — coupe les sons, les séquences, les effets, les sorties, l'écran de projection, et annule les attentes en cours | `default` |

Les compteurs d'**Étape suivante** et les états de **Basculer état** repartent à zéro quand le
serveur redémarre.

**Lumière** — pack `dmx`

| Bloc | Réglages | Sorties |
|---|---|---|
| Régler des canaux DMX | un périphérique, des canaux et leurs valeurs, un **fondu** | `success`, `error` |
| Régler des projecteurs | des projecteurs (vide = ceux qui sont sélectionnés), un ou plusieurs **rôles** à régler, choisis dans la liste de ceux de tes projecteurs, un **fondu** — chaque projecteur applique le rôle sur son propre canal ; ceux qui n'ont pas ce rôle sont ignorés | `success`, `error` |
| Régler le Nième rôle de la sélection | le rang du rôle, la valeur (au fader ou fixe), un **fondu** | `success`, `error` |
| Afficher les rôles de la sélection | le premier fader, le premier pad, combien — écrit sur chaque fader le rôle qu'il règle vraiment | `default` |
| Sélection projecteurs | des projecteurs, et le mode : Remplace, Ajoute ou Bascule | `default` |
| Éclairer les pads de sélection | le premier pad de la rangée, combien, la veilleuse en % — à poser après une sélection | `default` |
| Rappeler une mémoire | la mémoire, un **fondu** | `success`, `error` |
| Rappeler une mémoire (montée et descente) | la mémoire, un temps pour les canaux qui **montent**, un autre pour ceux qui **descendent** ([lequel prendre](#rappeler-une-mémoire-avec-deux-temps)) | `success`, `error` |
| Enregistrer une mémoire | un nom (facultatif) — crée une mémoire avec les canaux touchés depuis le dernier enregistrement | `success`, `error` |
| Enregistrer dans une mémoire | la mémoire à remplacer — elle garde son nom, et **perd** ce que tu n'as pas touché | `success`, `error` |
| Corriger une mémoire | la mémoire à corriger — seuls les canaux retouchés changent, elle **garde** tous les autres ([lequel prendre](#corriger-une-mémoire)) | `success`, `error` |
| Oublier les canaux touchés | — repart à zéro sans rien enregistrer | `default` |
| Couleur d'après une mémoire | la mémoire, le widget visé, la luminosité en % — donne au pad la couleur que sa mémoire produirait | `success`, `error` |
| Submaster (niveau d'une scène) | une mémoire ; son niveau vient du fader ou d'une valeur fixe | `success`, `error` |
| Donner une mémoire à un fader | la mémoire et le numéro du fader — c'est l'assignation d'une console | `success`, `error` |
| Niveau du fader (mémoire donnée) | le numéro du fader et son niveau — joue la mémoire qu'on lui a donnée, quelle qu'elle soit | `success`, `error` |
| Grand master (niveau général) | le niveau, au fader ou fixe — s'applique à tout ce qui sort | `default` |
| Effet sur des projecteurs | un nom, une forme (sinus, triangle, carré, chenillard, aléatoire), les projecteurs et le rôle animé (choisi dans la liste de ceux de tes projecteurs), min et max, période, décalage, largeur, durée, ce qui se passe à la fin | `success`, `error` |
| Effet sur des canaux DMX | pareil, mais sur des canaux (`1, 3-5`) d'un périphérique | `success`, `error` |
| Arrêter l'effet | son nom (vide = tous), et si on remet les valeurs d'avant | `default` |
| Entrer en mode aveugle | — | `blind` |
| Aveugle : appliquer et sortir | un fondu | `live` |
| Aveugle : annuler et sortir | — | `live` |
| Highlight (repérer) | allumer la sélection à fond / rendre la lumière d'avant | `success`, `error` |

**Son** — pack `audio`

| Bloc | Réglages | Sorties |
|---|---|---|
| Lecture audio | un fichier, un groupe de lecture, le mode (exclusif / superposé), la position de départ, le volume | `on_start`, `on_end`, `error` |
| Lecture du son choisi | un groupe, le volume, un **fichier de départ** — joue le son touché dans une *Liste de sons*, et le fichier de départ tant que rien n'a été choisi ; ce qui jouait sur le groupe est coupé net | `on_start`, `on_end`, `error` |
| Lecture en fondu | un fichier, un groupe, la durée du **fondu**, la position de départ, le volume — le son monte du silence au volume ; ce qui jouait sur le groupe est coupé net | `on_start`, `on_end`, `error` |
| Fondu enchaîné (audio) | les mêmes réglages — le son en cours sur le groupe descend pendant que le nouveau monte, puis s'arrête | `on_start`, `on_end`, `error` |
| Lecture d'un extrait | un fichier, un groupe, le début et la fin en secondes, le nombre de lectures (0 = sans fin), le volume, un **fondu** d'entrée — ce qui jouait sur le groupe est coupé net | `on_start`, `on_end`, `error` |
| Lecture / Pause | un fichier, un groupe, la position de départ, le volume — 1er appui lecture, suivant pause, puis reprise | `on_start`, `on_end`, `paused`, `resumed`, `error` |
| Lecture (banque de chansons) | un fichier, un groupe, le volume — reprend au même pad, passe au morceau d'un autre pad du même groupe | `on_start`, `on_end`, `paused`, `resumed`, `error` |
| Arrêt audio | un groupe, un **fondu** | `default` |
| Volume (audio) | un groupe, un niveau (au fader ou fixe), un **fondu** | `default` |
| Vitesse au fader (audio) | un groupe, la **course** en % — au milieu la vitesse est normale, en haut le son va plus vite et monte, en bas il ralentit et descend ([à savoir](#changer-la-vitesse-dun-son)) | `default` |
| Passe-bas au fader (audio) | un groupe — l'ouverture du filtre suit le fader : en haut rien n'est filtré, en bas il ne reste que le grave | `default` |
| Passe-haut au fader (audio) | un groupe — même chose à l'envers : en haut rien n'est filtré, en bas le grave a disparu. Se cumule avec le passe-bas | `default` |
| EQ grave au bouton (audio) | un groupe — le grave (sous ~200 Hz) suit le bouton : au milieu le son est intact, à gauche le grave disparaît presque, à droite il est poussé | `default` |
| EQ médium au bouton (audio) | un groupe — même geste sur le médium (autour de 1 kHz, la voix) | `default` |
| EQ aigu au bouton (audio) | un groupe — même geste sur l'aigu (au-dessus de ~4 kHz) | `default` |
| Écho au fader (audio) | un groupe, un retard en ms, un taux de répétitions — la quantité d'écho suit le fader | `default` |
| Reverb au fader (audio) | un groupe, une taille de salle, un amortissement — la quantité de reverb suit le fader | `default` |
| Sauter à (audio) | un groupe, une position en secondes | `default` |
| Précharger audio | un fichier — le prépare pour un départ sans délai | `default`, `error` |
| Boucle : marquer début | un groupe — à appuyer pendant la lecture | `default` |
| Boucle : marquer fin | un groupe — ferme la boucle ouverte | `activated`, `ignored` |
| Boucle : désactiver | un groupe | `default` |

**Projection** — pack `projection`, voir [l'écran de projection](#12-lécran-de-projection)

| Bloc | Réglages | Sorties |
|---|---|---|
| Projeter une image | une image importée, un **fondu** — elle remplace ce qui est à l'écran | `success`, `error` |
| Projeter une vidéo | une vidéo importée, un **fondu** — jouée une fois, sa dernière image reste à l'écran | `success`, `error` |
| Projeter une vidéo en boucle | les mêmes — elle recommence jusqu'à ce qu'un autre pad la remplace | `success`, `error` |
| Projeter une vidéo, puis noir | les mêmes — jouée une fois, puis l'écran passe au noir avec le même fondu | `success`, `error` |
| Projeter la caméra | un **fondu** — la caméra de l'ordinateur qui projette, sans son ; [à préparer avant](#projeter-la-caméra) | `default` |
| Surtitre suivant | une **liste** — après le dernier, plus rien à l'écran | `success`, `error` |
| Surtitre précédent | une **liste** — après *Effacer le surtitre*, remet celui qu'on vient d'effacer | `success`, `error` |
| Aller au surtitre n° | une **liste**, un **numéro** — `0` : revenir au début sans rien montrer | `success`, `error` |
| Effacer le surtitre | — la place est gardée | `default` |
| Noir à l'écran | un **fondu** | `default` |

**MIDI, OSC, séquences**

| Bloc | Pack | Réglages | Sorties |
|---|---|---|---|
| Sortie MIDI | `midi` | un périphérique, le type de message, le canal (0-15), la note ou le contrôleur, la valeur (ou `$v`) | `success`, `error` |
| Sortie OSC | `osc` | un périphérique, une adresse (`/cue/1`), des arguments (`"$v"` prend la valeur du geste) | `success`, `error` |
| Régler la luminosité Hue | `hue` | une ou plusieurs lampes, une luminosité 0-1 (`"$v"` prend la valeur du geste) — ne touche pas à l'allumage | `success`, `error` |
| Allumer/éteindre Hue | `hue` | une ou plusieurs lampes, l'état (allumé / éteint) | `success`, `error` |
| Lancer séquence | `sequences` | une séquence, la boucle | `default`, `error` |
| Arrêter séquence | `sequences` | une séquence | `default`, `error` |
| Arrêter toutes les séquences | `sequences` | — | `default` |
| Mettre en pause séquence | `sequences` | une séquence | `default`, `error` |
| Reprendre séquence | `sequences` | une séquence | `default`, `error` |

### Éviter qu'un double appui relance tout

Un doigt nerveux appuie deux fois sur le pad de la musique : sans précaution, elle repart du début
devant le public. Pose un bloc **Ignorer un double appui** juste après le Déclencheur, et branche la
suite sur sa sortie `passed`.

```
Déclencheur ─▶ Ignorer un double appui (1 s) ─ passed ─▶ Lecture audio
```

- **La durée part de l'appui qui est passé.** À 1 seconde, tout ce qui arrive dans la seconde est
  ignoré ; après, le pad répond de nouveau. Un appui ignoré ne prolonge pas l'attente. À 0, rien
  n'est ignoré.
- **Chaque pad compte ses propres appuis** : enchaîner vite deux pads différents marche toujours. Sur
  un même pad, l'écran, le contrôleur et le clavier comptent ensemble.
- **La sortie `ignored`** peut rester vide, ou servir à montrer que l'appui a été vu, avec un
  *Couleur du widget* par exemple.
- **Sur un flash** (allumé tant que le bouton du contrôleur est tenu), pose-le avant la Condition
  `v > 0`. Quand un appui est passé, son relâchement passe aussi, même longtemps après : la lumière ne
  reste pas allumée. Quand un appui est ignoré, son relâchement l'est aussi.
- **Pas sur un fader, un knob ou un XY.** Chaque mouvement y compte comme un appui : presque tout
  serait ignoré, et la lumière ou le volume resterait en route.

Ce que fait un second appui **voulu**, plus tard, se règle avec le bloc audio : voir
[Le son](#10-le-son).

### Commander une ampoule ou une prise connectée

Beaucoup d'appareils du réseau se commandent par une adresse web : leur notice donne une **méthode**
(GET, PUT, POST…), une **adresse**, et souvent un **contenu** à envoyer avec. Ce contenu est écrit en
JSON, une façon de noter des réglages : un nom entre guillemets, deux-points, sa valeur.

Pose un bloc **Appel HTTP** et recopie ces trois choses. Par exemple, pour allumer :

| Réglage | Valeur |
|---|---|
| Méthode | `PUT` |
| URL | `http://192.168.1.50/lampe` |
| Contenu (JSON) | `{"on": true}` |

- **Contenu vide** : l'adresse est appelée sans rien d'autre. Avec GET, le contenu part aussi, mais la
  plupart des appareils ne le lisent pas : prends la méthode de la notice.
- **Les guillemets sont droits** (`"`), autour de chaque nom et de chaque texte. Vrai et faux s'écrivent
  `true` et `false`, sans guillemets.
- **Un contenu mal écrit n'est pas envoyé** : le bloc sort par `error`. Pour voir la ligne et la colonne
  fautives, clique sur **Déclencher** sous les réglages du bloc : c'est écrit à `http_error`.
- **`"$v"`, guillemets compris, prend [la valeur du geste](#la-valeur-du-geste)** : `{"niveau": "$v"}`
  envoie `{"niveau": 0.5}` avec un fader à mi-course. Il doit être seul entre ses guillemets. Un simple
  clic sur un pad n'a pas de valeur : `$v` part alors tel quel.
- **Si l'appareil attend une autre échelle**, 0 à 254 par exemple, mets avant l'appel un bloc **Script
  Python** avec `ctx["niveau"] = round(ctx["v"] * 254)`, puis écris `"$niveau"` dans le contenu.

### Piloter un widget depuis un bloc

Le bloc **Commande widget** envoie une instruction au widget dont le flow tourne. Chaque sorte de
widget comprend les siennes et ignore le reste :

| Widget | Commande | Paramètres | Effet |
|---|---|---|---|
| Minuteur | `set_remaining` | `{"seconds": 90}` | force le temps restant |
| Liste à cocher | `add_item` | `{"text": "Nouvelle tâche"}` | ajoute une ligne |
| Fader, Knob | `set_value` | `{"v": 0.75}` | comme un contrôle physique |
| XY | `set_value` | `{"x": 0.2, "y": 0.8}` | déplace le point |
| Texte | `set_text` | `{"v": "..."}` | remplace le texte modifiable |
| Étiquette | `set_text` | `{"text": "..."}` | remplace le texte affiché |

Rien n'est enregistré : tout revient à la normale au rechargement de la page. Les pads, le
sélecteur de couleur et l'afficheur de projecteur n'ont pas de commande — le bloc **Couleur du
widget** les couvre.

Pour piloter un **autre** widget que celui dont le flow tourne, il faut passer par du code :
`pl.call(...)` vers un point d'entrée nommé posé sur le flow de la cible. Voir [pl.md](pl.md).

### Écrire du code dans un bloc

Dans un bloc **Script Python**, deux choses sont déjà là : `ctx`, ce que ton code sait du
déclenchement, et `pl`, tout le reste. `await` s'écrit directement, sans rien envelopper.

```python
pads = pl.view().widgets("pad")                      # les widgets de cette vue
pl.widget("Master").set(color="#ff0000")             # lire et écrire un widget
pl.entity("scene", "Noir")                           # un objet déclaré, par son NOM
await pl.emit(command="set_remaining", seconds=30)   # parler au widget
pl.state.set("banque", 2, scope="view")              # retenir entre deux appuis
await pl.wait(2)                                     # attendre, coupé par un Panic
```

Les packs installés ajoutent leurs propres verbes : `pl.dmx.send(...)`, `pl.audio.play(...)`,
`pl.midi.send(...)`, `pl.osc.send(...)`, `pl.sequence`,
`pl.effects`.

**La référence complète est dans [pl.md](pl.md)** : chaque verbe, ses paramètres, ce qu'il rend et
ce qui peut rater. Elle n'est pas recopiée ici, pour qu'il n'y ait qu'un seul endroit à tenir à
jour.

### Écrire ton propre bloc

*Construire → Bibliothèque de blocs.* Tu écris un bloc en Python avec exactement le mécanisme des
blocs fournis : une description (son nom, sa catégorie, ses réglages, ses sorties) et une fonction
qui dit quoi faire. Il apparaît aussitôt dans la palette.

**Où il est enregistré.** padloom2 installé avec la commande `padloom2` range tes blocs dans son
dossier de données (sous `blocks/`), à l'abri des mises à jour :

- un bloc que tu crées apparaît dans la palette sous **base**, quel que soit le pack choisi ;
- un bloc fourni par un pack se lit mais ne se modifie pas et ne se supprime pas. Son bouton
  **Personnaliser** en fait une copie à toi : même code, nom suivi de `_perso` (`assign_scene_perso`),
  libellé suivi de « (perso) », rangée avec les blocs de son pack. Tu modifies la copie comme tu
  veux ;
- l'original ne bouge pas : les flows qui l'emploient le gardent, et il reçoit les corrections des
  mises à jour. Pour qu'un flow prenne ta copie, pose-la à la place de l'original dans le flow ;
- aucun bloc ne se range dans un autre pack.

Une version modifiée d'un bloc de pack enregistrée avant l'arrivée de **Personnaliser** garde son
nom et remplace toujours l'originale. La supprimer fait revenir l'originale.

Depuis une copie du dépôt, le bloc va dans le dossier du pack choisi, et tout reste possible, y
compris modifier un bloc fourni par un pack. **Personnaliser** y range la copie dans le dossier du
pack d'origine.

Le détail, avec un exemple complet, est dans [pl.md](pl.md), section « Où écrire du code ».

---

## 8. Les contrôleurs physiques : MIDI, OSC, retour LED

Un widget peut être actionné autrement qu'au doigt sur l'écran — et par plusieurs choses à la
fois, de types différents. Tout se règle dans le **panneau du bloc Déclencheur**, sur la page de
blocs du widget.

### Lier un bouton physique

Pack `midi`. Panneau du bloc Déclencheur → **Apprendre** → appuie sur le bouton, ou bouge le
fader. La liaison est mémorisée sans que tu aies à connaître un numéro de note.

**Elle est propre à la vue.** Le même bouton physique peut piloter un widget différent selon la
vue affichée — c'est ce qui permet de changer tout le sens d'un contrôleur en changeant de vue,
sans rien reconfigurer.

Un pad envoie l'appui **et** le relâchement : c'est le même bouton, décrit deux fois. Une
Condition `v > 0` sépare les deux dans le flow.

Un [Pad (appui long)](#protéger-un-pad-dun-appui-involontaire) lié à un bouton physique part dès l'appui, même
bref : il n'est protégé qu'à l'écran.

### Éviter qu'un fader fasse sauter la lumière

Un même fader sert à plusieurs vues : la face dans l'une, le volume dans l'autre. Tu reviens à la
première, la face est à 80 %, mais le fader est resté à 20 % : au premier mouvement, la lumière
tombe d'un coup.

Pose un bloc **Reprise douce d'un fader** juste après le Déclencheur, dans chaque vue où ce fader
sert, et branche la suite sur sa sortie `passed` :

```
Déclencheur ─▶ Reprise douce d'un fader ─ passed ─▶ Submaster
```

Le fader ne commande rien tant qu'il n'est pas revenu à la valeur en place. Dès qu'il l'atteint ou la
dépasse, il reprend la main, et tout passe.

**À l'écran**, le widget reste sur la valeur en place. Un trait jaune montre où est ton fader, et
**▲ Monte** ou **▼ Descends** dans quel sens aller. Ils apparaissent au premier mouvement retenu, sur
les widgets *Fader*, *Fader (au relâchement)* et *Knob*. La sortie `held` part à chaque mouvement
retenu ; elle peut rester vide.

| Situation | Ce qui se passe |
|---|---|
| tu bouges vite, sans avoir rien fait d'autre | tout passe, même si le contrôleur saute des valeurs |
| tu bouges le fader **à l'écran** | ça passe toujours ; c'est cette valeur que le fader physique doit rejoindre ensuite, même sans changement de vue |
| le fader est déjà à la bonne hauteur (à 2 % près) | rien n'est retenu |
| premier mouvement après le démarrage de padloom2 | la valeur en place n'est pas connue : ça passe. Sauf pour le général et les submasters, dont le niveau est connu |
| contrôleur débranché puis rebranché | le fader est retenu s'il a bougé entre-temps |
| un *Panic*, un pad à valeur fixe ou une autre vue a changé le **général** ou un **submaster** | c'est ce nouveau niveau qu'il faut rejoindre. Relie la sortie `passed` directement au bloc de niveau |
| une mémoire, un pad ou une séquence a changé **autre chose** (des canaux, un volume) | le bloc ne le voit pas : il attend la dernière valeur passée par ce widget, et la lumière ou le son peut sauter à cet endroit |
| deux tablettes montrent deux vues qui utilisent ce fader | un fader MIDI n'en commande qu'une. Quand il passe à l'autre, il est retenu de la même façon |

- **Pas sur un réglage présent dans plusieurs vues**, par exemple le même volume partout : le fader y est
  déjà au bon niveau, et le bloc lui ferait rejoindre une ancienne valeur. Le général et les submasters
  n'ont pas ce problème.
- **Pas sur un fader qui suit la sélection** : la valeur à rejoindre serait celle du projecteur d'avant.
- Un pad, une séquence ou un horaire passent toujours : le bloc ne retient que les faders et les
  boutons rotatifs, en MIDI et en OSC.

### Déclencher par OSC

Pack `osc`. padloom2 écoute les messages OSC sur le port UDP **9000** de la machine (réglable, et
désactivable).

Dans le panneau du bloc Déclencheur, champ **Entrée OSC** : tape l'adresse (`/pad/1`, les jokers
`*` sont acceptés : `/pad/*`) ou clique **Apprendre** puis envoie le message depuis ton
application — l'adresse est recopiée.

Le premier argument numérique devient `v`, de 0 à 1, comme un fader ; un message sans argument
vaut 1. L'adresse et les arguments complets restent disponibles pour un script. Si tu bouges un
fader OSC très vite, seul le dernier message est pris en compte.

Pas d'authentification : à réserver à un réseau de confiance.

### Déclencher à heure fixe

Pack `scheduler`. Dans le panneau du bloc Déclencheur, rubrique **Planifié** : règle **Toutes les
N secondes**, ou **À** une heure précise (avec les jours de la semaine si tu veux la limiter). Le
flow part tout seul, même si aucune vue n'est ouverte dans un Player. L'heure est celle de la
machine qui fait tourner padloom2 ; un déclenchement manqué parce qu'elle était éteinte est
sauté. Dans le flow, `v` vaut 1, et *Selon l'origine* sort par `schedule`.

### Le retour LED

Quand un widget est lié à un pad coloré, un bloc peut y pousser une couleur — **Couleur du pad +
LED physique** allume l'écran et le bouton en même temps.

Le pack `dmx` s'en sert tout seul : dès qu'un envoi touche les canaux d'un projecteur, le pad qui
le représente prend sa couleur réelle, sans délai perceptible. L'intensité compte : gradateur fermé,
bouton éteint.

Le contrôleur montre **la vue ouverte dans le Player**. Un son ou une lumière qui change pour un pad
d'une autre vue n'allume rien sur le contrôleur.

Un seuil à connaître : **une couleur trop sombre éteint la LED** tout en restant visible à
l'écran. C'est ce qui permet à un pad d'être éteint au repos sur le contrôleur et quand même
lisible sur l'écran. En pratique, en dessous d'un quart de luminosité, le bouton physique
s'éteint.

**Launchpad** : le passage en mode programmeur est automatique. Choisis le port dont le nom
contient « MIDI ».

---

## 9. Le Player

Vue plein écran, sans navigation. Actionner un widget exécute son flow tout de suite ; les retours
— la couleur d'un pad, un afficheur de projecteur, un vumètre — arrivent en direct.

Pour passer d'une vue à l'autre sur le même Player, utilise le bloc **Changer de vue**.

Pour lancer les pads avec le clavier de l'ordinateur ou une télécommande de présentation, pose un
widget **Clavier** dans la vue ([jouer les pads au clavier](#jouer-les-pads-au-clavier)).

> ⚠️ **N'ouvre pas la même vue dans deux onglets en même temps**, ni deux vues liées au même
> contrôleur physique. Quand un bouton physique est enfoncé, padloom2 ne peut pas deviner quel
> onglet tu regardes, et le comportement devient imprévisible.

Un bouton **Plein écran** discret, en haut à droite, apparaît au survol. Sur téléphone, la grille
est mise à l'échelle pour occuper tout l'écran disponible, en portrait comme en paysage ; sur
ordinateur l'affichage garde la taille que tu as réglée. Si la vue est plus grande que la fenêtre,
elle part du coin en haut à gauche et se parcourt en défilant.

**Installer le Player comme une application** sur un téléphone (« Ajouter à l'écran d'accueil »)
demande une connexion sécurisée, ce que l'adresse habituelle en `:8080` ne permet pas. padloom2
est aussi servi en HTTPS sur `:8443` pour ça ; la procédure est dans deploy.md. En
attendant, le bouton Plein écran donne le même résultat visuel sans rien installer.

### Prévenir les coulisses sans parler

Quelqu'un attend en coulisses pour tirer un rideau ou lancer une entrée. Avec le widget **Signal**, tu le préviens
depuis la régie, et son téléphone sert de voyant.

**En régie.** Pose un widget **Signal** par poste, et donne-lui un nom : « Cour », « Jardin ». C'est son seul
réglage.

**En coulisses.** Sur l'ordinateur, ouvre *Déclarer → Signaux* : chaque poste a son **QR code**. Relie le téléphone au même
réseau et scanne le code avec son appareil photo : le poste s'ouvre, l'écran devient noir, « En attente ». Ajoute alors la
page aux favoris, le poste est dans l'adresse.

Sans appareil photo, tape l'adresse écrite au-dessus des codes, par exemple `http://192.168.1.20:8000/p/signaux`, puis
choisis le poste.

- **« Les téléphones ne peuvent pas joindre padloom2 »** : il a été lancé pour cet ordinateur seulement. Relance-le avec
  l'option `--host 0.0.0.0`.
- **Le code est scanné mais la page ne s'ouvre pas** : le téléphone est sur un autre réseau, souvent ses données mobiles, ou
  le pare-feu de l'ordinateur bloque padloom2. Un ordinateur relié à deux réseaux, ou à un VPN, peut aussi donner la mauvaise
  adresse : ouvre la page *Signaux* par l'adresse du bon réseau, les codes prennent celle-là.
- **L'adresse de l'ordinateur peut changer** d'un jour à l'autre : scanne de nouveau si le favori ne répond plus.

| En régie | Sur le téléphone |
|---|---|
| **Prépare-toi** | tout l'écran passe à l'orange, avec le mot en grand |
| le widget affiche **Prêt** | la personne a touché l'écran, n'importe où |
| **Top** | tout l'écran passe au vert, avec le mot en grand, puis revient au noir au bout de dix secondes |
| **Annuler** | l'écran revient au noir |
| un message du widget [Messages](#échanger-des-messages-avec-les-coulisses) | tout l'écran passe au bleu, ou au rouge pour « Problème ». Le toucher dit *vu* |

Les mots sont toujours écrits : personne n'a besoin de distinguer l'orange du vert.

**Un problème en coulisses ?** En bas du téléphone, garde **Problème** appuyé une seconde. Il s'affiche en régie, dans le widget
**Messages**, avec le nom du poste. Le téléphone dit s'il a été vu, et par qui ; *Retirer*, gardé appuyé lui aussi, l'enlève. Le
bouton reste là pendant un « Prépare-toi ». Il n'apparaît que si le projet a un widget **Messages**.

> ⚠️ **Coupe la mise en veille du téléphone**, sinon son écran s'éteint et le signal ne se voit pas. Sur iPhone :
> *Réglages → Luminosité et affichage → Verrouillage automatique → Jamais*. Sur Android : *Paramètres → Affichage →
> Mise en veille de l'écran*, au plus long. La page garde elle-même l'écran allumé si elle est ouverte en HTTPS ;
> ailleurs, le navigateur ne lui en donne pas le droit, et elle l'affiche.

Avant la représentation : branche le téléphone, baisse sa luminosité, coupe sa sonnerie et ses notifications, puis
essaie chaque poste depuis l'endroit où la personne se tiendra.

- **Regarde le widget avant de compter dessus.** « Aucun téléphone » : la page est fermée, l'écran est éteint ou le
  réseau ne porte pas jusque-là. Le signal ne sera pas vu.
- **Si la liaison se coupe**, le téléphone affiche « Liaison perdue » et le widget « Aucun téléphone », en quatre
  secondes au plus. La page se reconnecte seule et retrouve le signal en cours. Un signal resté bloqué n'arrive pas
  en retard : le widget dit qu'il n'est pas parti, appuie à nouveau.
- **Si padloom2 redémarre**, tous les postes repassent au repos.
- **Deux téléphones sur le même poste** reçoivent le même signal, et le widget compte les réponses.
- Les signaux marchent quand le [spectacle est verrouillé](#verrouiller-le-spectacle).

La vue d'exemple *Coulisses* a trois postes prêts à essayer ([la fiche](packs/exemples.md)). Tout ce que le widget peut
afficher est dans [packs/signaux.md](packs/signaux.md).

### Échanger des messages avec les coulisses

Si le régisseur plateau a une tablette avec une vue de padloom2, le widget **Messages** sert dans les deux sens, sans
clavier : **Prêt**, **Attends**, **Problème**, **Retard 5 min**.

1. Pose le widget **Messages** dans la vue de la régie, et nomme-le « Régie ».
2. Pose-le aussi dans la vue de la tablette, dans le même projet, et nomme-le « Plateau ».
3. Ouvre les deux vues dans le Player. En haut du widget, chacun lit *avec Plateau* ou *avec Régie* : la liaison est faite.

Touche un message : il s'affiche en grand et en couleur sur l'autre écran, avec ton nom et son âge. **Celui qui le reçoit le
touche**, et tu lis *Vu* au-dessus de tes boutons. Tant que tu lis *Pas encore vu*, il est à l'écran, mais personne n'a
répondu.

**Les téléphones des coulisses les reçoivent aussi**, ceux qui sont ouverts sur un poste de la page *Signaux* : plein écran,
avec qui l'envoie et depuis quand. Un signal passe toujours devant ; le message pas encore vu revient ensuite. Si une tablette et
un téléphone sont au même poste, *Vu : Plateau (1 sur 2)* dit qu'un seul des deux a répondu.

- **Un seul message en place par poste** : le suivant le remplace, *Retirer* l'enlève. Le « Problème » d'un téléphone a sa place
  à part : « Prêt » touché sur la tablette ne l'efface pas.
- **Personne en face** : la page est fermée, l'écran est éteint ou le réseau ne porte pas. Vérifie aussi que les deux widgets
  ont un nom **différent**, dans le même projet.
- **Après une coupure**, un message arrivé en retard est dans un cadre en pointillés, avec son âge : ce n'est pas un nouveau.
- **Si padloom2 redémarre**, les messages sont effacés, et chaque écran dit lequel renvoyer.
- Aucun son, et les messages marchent quand le [spectacle est verrouillé](#verrouiller-le-spectacle).

Les vues d'exemple *Théâtre* et *Coulisses* sont faites ainsi : ouvre l'une sur l'ordinateur, l'autre sur la tablette.

Comme pour les signaux, coupe la mise en veille de la tablette, et essaie depuis l'endroit où elle servira. Tout ce que le
widget peut afficher est dans [packs/signaux.md](packs/signaux.md#messages).

### Vérifier avant le spectacle

Avant l'arrivée du public, ouvre *Déclarer → Vérifier avant le spectacle*. La page regarde tout le projet et
donne la liste de ce qui empêcherait de jouer :

- un son, une image ou une vidéo qui n'est plus à sa place, un son que padloom2 ne sait pas lire ;
- un bloc resté sans mémoire, sans fichier ou sans projecteur, ou qui en vise un que tu as supprimé ;
- un contrôleur MIDI ou un boîtier DMX USB débranché, une sortie son absente, celle que tu as choisie ou celle par défaut ;
- des projecteurs [mal adressés](#deux-projecteurs-sur-les-mêmes-canaux).

Chaque ligne a un lien vers l'endroit à corriger. Corrige, reviens, clique sur **Vérifier à nouveau**. Quand
tout va bien, la page affiche **Rien à signaler**.

> ⚠️ Un univers Art-Net ou une cible OSC reçoit sans jamais répondre : padloom2 ne peut pas savoir s'il est
> allumé. La page les range sous **À essayer toi-même**. « Rien à signaler » ne remplace donc pas un essai de
> chaque appareil, lumière allumée et enceintes ouvertes.

Vérifier ne lance aucun pad et n'envoie rien : tu peux le faire à tout moment, même spectacle verrouillé. Le
détail est dans [packs/verification.md](packs/verification.md).

### Verrouiller le spectacle

Avant la représentation, *Déclarer → Verrou de spectacle* → **Verrouiller le spectacle**. À partir de là,
plus rien ne peut être modifié ni effacé par accident, sur aucun écran : une vue, un bloc, une mémoire, un
son importé. Tout ce qui se joue continue de marcher, depuis le Player comme depuis un contrôleur, y
compris un pad qui enregistre une mémoire.

Pour déverrouiller, garde le bouton de la même page appuyé **deux secondes**. Le verrou reste en place si
padloom2 redémarre.

> ⚠️ Pendant le verrou, l'éditeur de vue garde ses boutons. Si tu y déplaces un widget, il semble bouger et
> un message rouge apparaît : rien n'est enregistré, recharge la page pour le revoir à sa place.

Il n'y a pas de code : le verrou protège d'un geste malheureux, pas d'une personne qui voudrait nuire. Le
détail de ce qui est refusé et permis est dans [packs/verrou.md](packs/verrou.md).

---

## 10. Le son

Pack `audio`.

**Où vivent les fichiers.** Dans une bibliothèque de sons sur la machine. Le champ « Fichier » d'un
bloc audio ouvre un navigateur qui la parcourt, avec un bouton pour importer un son depuis ton
ordinateur. Le dossier `projection` qu'on y voit parfois contient les
[images et vidéos projetées](#12-lécran-de-projection) : il ne se renomme pas. Un son importé n'en écrase jamais
un autre : un fichier de même nom arrive sous un nom suivi d'un numéro.

**Les formats.** WAV, FLAC, AIFF, MP3 et OGG. Un **M4A** (le format des achats iTunes et des mémos vocaux d'un
iPhone) ne se lit pas : padloom2 le refuse à l'import. Convertis-le en WAV, FLAC ou MP3 avec un logiciel de son,
puis importe le résultat. Changer la fin de son nom ne suffit pas, le contenu est vérifié. Un M4A déjà dans la
bibliothèque y reste, avec la mention « ne se lit pas », et
[Vérifier avant le spectacle](#vérifier-avant-le-spectacle) signale les blocs qui le jouent.

**Renommer, déplacer, supprimer.** Dans ce navigateur, passe la souris sur une ligne : ✏️ la renomme, 🗑 la
supprime, et la glisser sur un dossier l'y range.

- **Les blocs suivent.** Renomme ou déplace un son, ou tout un dossier : le nouveau nom est repris partout, dans
  les pads et les séquences de tous tes projets, les modèles de vue et les versions gardées. padloom2 te dit
  combien de blocs ont changé et où, puis recharge la page.
- **Un script, non.** S'il écrit l'ancien nom, padloom2 te dit où : change-le à la main.
- **Avant de supprimer**, tu vois combien de blocs jouent ce son et lesquels. Supprimé, ils ne joueront plus rien.
- **Ferme les autres onglets** où tu modifies des blocs ou une séquence : ils gardent l'ancien nom à l'écran, et le
  remettraient à la prochaine modification. Une séquence en train de jouer garde aussi l'ancien nom jusqu'à ce que
  tu la relances.
- Un fichier renommé **hors de padloom2**, dans le Finder ou l'Explorateur, n'est pas suivi.

**La sortie matérielle** se choisit dans *Déclarer → Sortie audio* : c'est un réglage de l'ordinateur, pas du
projet, et il est gardé quand padloom2 redémarre. Si l'appareil choisi n'est pas branché au démarrage, le son sort
par la sortie par défaut de l'ordinateur ; la page et [Vérifier avant le
spectacle](#vérifier-avant-le-spectacle) le disent. Ton choix n'est pas oublié : branche l'appareil, puis relance
padloom2.

### Mettre les sons au même niveau

Une musique et un bruitage venus de sources différentes n'ont pas le même volume : l'un couvre l'autre, et tu
passes le spectacle la main sur le fader. *Déclarer → Sortie audio*, partie **Niveau des sons**, donne la liste
des sons du projet avec leur niveau et propose une correction pour chacun.

Le niveau affiché est celui que l'**oreille** perçoit, en **LUFS**, l'unité de la radio et de la télévision : plus
le nombre est proche de zéro, plus le son est fort. Les silences ne comptent pas. La correction amène chaque son à
−18 LUFS, le niveau commun.

| Bouton | Ce qu'il fait |
|---|---|
| **Accepter** | garde la correction de ce son |
| **Tout accepter** | garde toutes celles qui sont proposées |
| **Retirer**, **Tout retirer** | rend leur niveau d'origine aux sons corrigés |

- **Rien ne change sans ton accord.** Un son sans correction acceptée sort tel quel, et le fichier n'est jamais
  modifié.
- **Une correction compte à partir de la lecture suivante**, pour tous les blocs de lecture, les séquences et les
  scripts. Un son en cours garde son niveau. Le premier départ après un changement relit le fichier : pour un long
  morceau, prépare-le avec *Précharger audio*.
- **Le volume réglé dans un bloc s'applique par-dessus.** Si tu avais déjà baissé une musique trop forte à la main,
  remets son bloc à 100 % après avoir accepté.
- **Un son n'est jamais monté au point de saturer.** Un claquement sec, très bref, atteint vite son maximum tout en
  restant faible à l'oreille : la page dit alors de combien il reste sous les autres. Pour les rapprocher, baisse le
  volume des autres.
- **Le fichier est mesuré en entier.** Un morceau calme qui finit très fort a une seule correction ; *Lecture d'un
  extrait* la reprend telle quelle.

La mesure se fait en arrière-plan, sans gêner ce qui joue : la page se complète toute seule. Compte une vingtaine de
secondes pour une heure de son. Elle est refaite quand padloom2 redémarre ; les corrections, elles, restent.

**La correction appartient au son, pas à son nom.** Elle suit un fichier renommé ou déplacé. Un fichier retouché dans un logiciel de son est un autre
son : il est mesuré à nouveau. Elle vaut dans **tous les projets** de l'ordinateur qui jouent ce son, et la retirer
la retire partout.

**Elle part avec l'export du projet où tu l'as acceptée.** Quand la page dit « accepté dans un autre projet »,
clique sur **Garder ici aussi** pour qu'elle parte également avec celui-ci. Sans cela, elle disparaît si tu supprimes
l'autre projet.

La page liste les sons choisis dans les blocs et ceux qu'un script nomme en entier. Un nom de fichier que ton script
fabrique au moment de jouer n'y figure pas. Accepter et retirer sont refusés quand le
[spectacle est verrouillé](#verrouiller-le-spectacle).

### Lancer et enchaîner les sons

**Un groupe de lecture est un nom que tu choisis**, pas une sortie physique. Deux sons lancés sur
le même groupe se disputent la place — c'est ce qu'on veut pour une bande-son, où le morceau
suivant remplace le précédent. Sur deux groupes différents, ils se superposent. Le mode
**exclusif** remplace, le mode **superposé** ajoute.

Quand plusieurs sons sont superposés sur un groupe, **Arrêt audio**, *Panic* et tout son lancé en mode
exclusif les arrêtent tous. Le **volume** les règle tous ensemble et garde leur équilibre : un son deux fois moins
fort que le dernier lancé le reste, et un fader descendu à zéro puis remonté les ramène tous. La vitesse les change tous aussi. La pause et les
filtres n'agissent que sur le dernier lancé ; quand il se termine, ils agissent sur le précédent. Pour régler
chaque son à part, donne-lui son groupe.

Ce nom sert ensuite partout : le bloc Arrêt, le bloc Volume, le vumètre, le spectre et le lecteur
audio désignent tous le groupe par son nom.

#### Choisir un son en jouant

Le widget **Liste de sons** montre les sons d'un dossier de la bibliothèque. Tu touches un titre, il est choisi.

1. Pose une *Liste de sons* dans ta vue et écris son **Dossier de départ**, par exemple `musiques/samedi`. Vide, elle
   montre toute la bibliothèque.
2. Dans ses blocs, branche **Lecture du son choisi** sur le Déclencheur.
3. Dans le Player, touche un titre : il part, et remplace celui qui jouait sur le groupe.

- **Se déplacer.** Touche un dossier pour y entrer, **‹** pour remonter. **↻** relit le dossier, après l'ajout d'un son.
- **Préparer une playlist.** Range les sons dans un dossier à eux. Ils sont classés par nom de fichier : commence les noms
  par `01`, `02`, `03` pour fixer l'ordre. La liste ne passe pas seule au titre suivant.
- **Le titre affiché** est le nom du fichier, sans sa fin (`.mp3`, `.flac`…).
- **Choisir sans jouer.** Branche un *Script Python* à la place : il reçoit le fichier dans `ctx["file"]`. La vue d'exemple
  *DJ* le fait : le morceau touché attend le bouton *LECTURE*.
- **L'export du projet** emporte les fichiers que tes blocs nomment, pas le contenu du dossier : copie-le à part sur un
  autre ordinateur.

#### Changer la vitesse d'un son

Pose un *Slider* et branche **Vitesse au fader (audio)** sur son Déclencheur. Fader au milieu, le son va à sa vitesse ; plus
haut, il accélère et devient plus aigu ; plus bas, il ralentit et devient plus grave, comme un disque.

- **La course.** 8 % de chaque côté par défaut, de quoi rapprocher deux morceaux au **tempo** voisin (le tempo : le nombre
  de battements par minute). Une course plus grande va plus loin, avec un réglage moins fin.
- **Au lancement d'un son**, la vitesse redevient normale, où que soit le fader.
- **Les secondes sont celles du morceau.** *Sauter à*, les boucles et les extraits tombent au même endroit quelle que soit la
  vitesse. Le temps restant du lecteur, lui, est le temps à attendre.
- **Mettre deux morceaux ensemble** : la vue d'exemple *DJ* le fait, avec un tempo tapé au doigt et un bouton *Caler*
  ([la fiche](packs/exemples.md)).

#### Fondus

**Commencer un son en douceur, passer d'un son à l'autre.** Deux blocs, avec les mêmes réglages :

- **Lecture en fondu** fait monter un son du silence jusqu'à son volume. Si un autre son jouait sur
  le même groupe, il est coupé net.
- **Fondu enchaîné (audio)** fait descendre le son en cours sur le groupe pendant que le nouveau
  monte. À la fin du fondu, l'ancien s'arrête tout seul. Si rien ne jouait, le nouveau monte seul.

Le **volume** réglé dans le bloc est celui atteint à la fin du fondu. Un fondu de 0 seconde donne un
départ net.

Ce qui se passe si tu interviens **pendant** le fondu :

| Tu fais… | Il se passe |
|---|---|
| **Arrêt audio**, ou *Panic* | les deux sons s'arrêtent |
| **Arrêt audio** avec un fondu | les deux descendent sur cette durée, puis s'arrêtent |
| **Volume (audio)** | le nouveau son arrive au volume que tu viens de donner. Baisser baisse aussi l'ancien ; monter ne le ramène pas |
| **Lecture / Pause** (mettre en pause) | les deux se figent, et le fondu se termine à la reprise |
| un autre **Fondu enchaîné**, ou le même une seconde fois | le dernier demandé monte, tous les autres descendent |
| **Lecture audio** en mode exclusif, ou **Lecture en fondu**, sur le même groupe | tout est coupé net, seul le nouveau joue |

Pendant un fondu enchaîné, le vumètre, le spectre et le lecteur audio montrent le nouveau son. La
sortie `on_end` de l'ancien ne part pas : il a été remplacé, il n'est pas allé au bout. Ses actions
encore en attente (un effet lumière prévu trente secondes plus tard, par exemple) sont annulées. Si le
fichier du nouveau son est introuvable, l'ancien continue comme si de rien n'était.

**Ne jouer qu'une partie d'un son, ou la répéter.** *Lecture d'un extrait* joue le passage situé entre
**Début** et **Fin**, autant de fois que demandé :

| Tu veux… | Début | Fin | Nombre de lectures |
|---|---|---|---|
| le refrain seul, de 1 min 02 à 1 min 30 | 62 | 90 | 1 |
| une cloche qui sonne trois fois | 0 | vide | 3 |
| une ambiance qui tourne jusqu'à ce que tu l'arrêtes | 0 | vide | 0 |

- **Les deux temps se comptent en secondes depuis le début du fichier**, avec des décimales si besoin.
  Une fin vide, ou plus loin que la fin du fichier, veut dire la fin du fichier.
- **D'une lecture à la suivante**, le son se raccorde en cinq millisecondes : ni claquement, ni
  silence. Le passage reprend exactement à son début : pour qu'une musique reste en mesure, donne-lui
  une durée qui tombe juste. Pour une cloche, le silence entre deux coups est celui de la fin du fichier.
- **Fondu** fait monter le son depuis le silence au début de la première lecture. Les suivantes s'enchaînent
  au volume. Pour une ambiance qui tourne, mets 0 lecture et trois secondes de fondu.
- **`on_end` part une seule fois**, après la dernière lecture. Sans fin, il ne part jamais : branche la
  suite derrière l'*Arrêt audio*.
- **Un réglage impossible sort par `error`** et laisse jouer le son en cours : un début après la fin du
  fichier, une fin avant le début, un passage de moins de 0,05 seconde, un nombre de lectures négatif ou
  à virgule.

Les autres blocs du groupe agissent sur l'extrait comme sur un son entier, avec ces précisions :

| Bloc | Sur un extrait |
|---|---|
| **Arrêt audio** sans fondu, ou *Panic* | le son se tait en cinq millisecondes, sans claquer |
| **Arrêt audio** avec un fondu, **Fondu enchaîné** | l'extrait continue de tourner pendant qu'il descend |
| **Lecture / Pause** | la place et le nombre de lectures restantes sont gardés |
| **Sauter à** | la position est celle du fichier. Avant le passage, il reprend à son début ; après, la lecture en cours est finie et la suivante commence |
| **Boucle : marquer début** et **fin** | la petite boucle tourne dans le passage sans compter de lecture. **Désactiver** reprend le passage là où il en est. Pour une boucle prévue d'avance, règle plutôt le début et la fin de l'extrait |

Le **lecteur audio** montre la forme d'onde du fichier entier, avec ce qui n'est pas joué en plus pâle.
Le temps restant est celui de la lecture en cours, pas de toutes celles qui suivent.

**Faire suivre un son par un autre** : branche un bloc de lecture sur la sortie `on_end` du premier
pour qu'il parte à la fin, ou *Fondu enchaîné* derrière un *Delay* branché sur `on_start` pour
qu'il parte à un moment précis. Les deux sons peuvent garder le même groupe.

**Arrêter un son au bout d'un moment** : branche un *Delay* sur sa sortie `on_start`, puis *Arrêt audio*.
Ce qui est branché derrière l'arrêt s'exécute, une fois le fondu terminé s'il y en a un. Les autres
actions en attente, branchées elles aussi sur ce `on_start`, continuent : pour les annuler, arrête le son
depuis un autre pad.

**Le pad d'une banque de chansons** — le bloc *Lecture (banque de chansons)* — devient rouge
pendant la lecture, orange en pause, et reprend sa couleur à la fin. Appuyer à nouveau dessus
reprend la lecture ; appuyer sur un autre pad du même groupe passe à son morceau.

**Ce que fait un second appui sur le pad d'une musique** dépend des blocs que tu poses :

| Tu veux que le second appui… | Pose |
|---|---|
| relance la musique du début | **Lecture audio**, en mode exclusif |
| la mette en pause, puis la reprenne | **Lecture / Pause**, ou **Lecture (banque de chansons)** |
| l'arrête, le suivant repartant du début | **Lecture / Pause**, puis un **Arrêt audio** du même groupe branché sur sa sortie `paused` |
| ne fasse rien | **Ignorer un double appui** réglé sur la durée du morceau, puis **Lecture audio** sur sa sortie `passed` |

Dans le dernier cas, le pad reste sourd toute la durée réglée, même si tu as coupé la musique entre
temps avec un autre pad. Dans les trois premiers, un **Ignorer un double appui** d'une seconde devant
le bloc audio évite qu'un appui en double compte pour un second appui.

---

## 11. La lumière

Pack `dmx`. Tout ce qui suit disparaît si on le retire.

De quoi piloter beaucoup de circuits — dix-huit projecteurs RGB, par exemple — avec peu de faders,
à la manière d'une console.

### Patcher les projecteurs

*Déclarer → Projecteurs.* Un projecteur, c'est un périphérique DMX, un **canal de base** et la
liste de ses **rôles** : quel canal fait quoi, compté à partir du canal de base.

Les rôles sont des noms libres. `red`, `green`, `blue` et `dimmer` sont ceux que lisent
l'afficheur de projecteur et le retour LED, mais tu peux en inventer d'autres — `mode`, `pan`,
`tilt`. Une **catégorie**, texte libre elle aussi (« Face », « Contre »), sert à les regrouper
visuellement sur la page.

**Partir d'un modèle.** À la création d'un projecteur, le champ « Modèle » remplit le nom, la
catégorie et les rôles à ta place. Il propose deux listes :

| | |
|---|---|
| **Livrés avec padloom2** | les appareils courants, sans marque (voir le tableau plus bas). Tu ne peux ni les modifier ni les supprimer |
| **Mes modèles** | ceux que tu as enregistrés, communs à tous les projets. La liste n'apparaît que s'il y en a |

Les modèles livrés, et ce que fait chaque canal, dans l'ordre :

| Modèle | Canaux |
|---|---|
| Gradateur | `dimmer` |
| PAR LED RGB | `red`, `green`, `blue` |
| PAR LED RGB + dimmer | `dimmer`, `red`, `green`, `blue` |
| PAR LED RGB + dimmer, strobe | `dimmer`, `red`, `green`, `blue`, `strobe` |
| PAR LED RGB + programmes | `dimmer`, `red`, `green`, `blue`, `strobe`, `mode`, `speed` |
| PAR LED RGBW, + dimmer, + dimmer et strobe, + programmes | les mêmes, avec `white` après `blue` |
| PAR LED RGBWA+UV, + dimmer, + dimmer et strobe | les mêmes, avec `white`, `amber`, `uv` après `blue` |
| Stroboscope | `dimmer`, `strobe` |

- `dimmer` est l'intensité générale, `strobe` le stroboscope, `amber` l'ambre et `uv` la lumière noire.
- **Gradateur** sert aux projecteurs traditionnels (PC, découpe, PAR à lampe) : un par circuit. Pour
  un bloc de puissance à six circuits, crée six projecteurs, sur six canaux qui se suivent.
- **+ programmes** : beaucoup de PAR LED ont un canal `mode` qui lance leurs programmes intégrés, et
  un canal `speed` pour leur vitesse. En général, `mode` à 0 te laisse
  choisir la couleur avec `red`, `green` et `blue`.

**Vérifie l'ordre des canaux dans la notice.** Il change d'un appareil à l'autre, même entre deux
PAR LED qui se ressemblent : l'un met l'intensité en premier, l'autre en dernier. La notice donne un
tableau par **mode DMX** (« 4CH », « 7CH »…) :

1. règle l'appareil sur un mode, avec son menu ou ses interrupteurs ;
2. choisis le modèle qui a le même nombre de canaux ;
3. compare chaque ligne au tableau de la notice et corrige les **décalages**. Le canal 1 de la
   notice est le décalage 0, le canal 2 le décalage 1, et ainsi de suite.

Si le rouge allume le vert, ou si rien ne s'allume, c'est presque toujours là que ça se joue.

**Garder ton propre modèle.** Une fois les décalages justes, **Enregistrer comme modèle** range le
nom, la catégorie et les rôles dans *Mes modèles* : le projecteur suivant du même type se crée sans
rien retaper. Pour en supprimer un, ouvre *Mes modèles de projecteurs* au bas de la page. Pour le
modifier, va dans *Déclarer → Modèles de projecteur*.

Un modèle, livré ou à toi, est **copié** dans le projecteur : le modifier, ou installer une nouvelle
version de padloom2, ne change pas les projecteurs déjà créés.

#### Deux projecteurs sur les mêmes canaux

En haut de la page *Projecteurs*, un encadré **Adresses à corriger** nomme les projecteurs mal adressés et
les canaux en cause. Il apparaît dans deux cas :

| | Exemple | Ce qui se passe |
|---|---|---|
| **Des canaux partagés** | un PAR sur les canaux 20 à 22, une face sur le 22 | monter la face allume aussi le bleu du PAR |
| **Au-delà de 512** | une lyre de cinq canaux à l'adresse 510 | un périphérique DMX s'arrête au canal 512 : les deux derniers canaux de la lyre ne reçoivent rien |

Ouvre le projecteur (sa catégorie porte la mention *à corriger*), change son canal de base, puis règle la même
adresse sur l'appareil. L'alerte disparaît dès que tu enregistres.

**Deux projecteurs peuvent partager une adresse exprès**, pour faire toujours la même chose. S'ils ont le même
canal de base **et** les mêmes rôles, padloom2 l'indique hors de l'encadré, sans le compter comme une erreur. Lis
quand même la ligne : un projecteur que tu as oublié d'adresser y apparaît aussi.

À savoir :

- C'est une alerte : rien n'est bloqué, et la lumière sort comme avant.
- Un projecteur occupe tous les canaux, de son canal de base à son dernier rôle, y compris ceux que tu n'as
  pas nommés entre les deux.
- Seuls les projecteurs du projet ouvert, sur un même périphérique, sont comparés. Deux périphériques réglés
  sur le même univers Art-Net ne le sont pas.

#### Imprimer la feuille d'accroche

Le bouton **Imprimer**, en haut de la page *Projecteurs*, sort la
liste à emporter en haut de l'échelle, sur papier ou en PDF : une ligne par projecteur, rangée par
périphérique, puis par adresse.

| Colonne | Ce qu'elle dit |
|---|---|
| Périphérique | l'univers ou le boîtier DMX sur lequel le projecteur est branché |
| Adresse | l'adresse DMX à régler sur l'appareil : son canal de base |
| Projecteur, Catégorie | comme sur la page |
| Canaux | les canaux occupés, du canal de base au dernier rôle déclaré |
| Rôles | ce que fait chaque canal, avec son vrai numéro : `12 red` |

- Les alertes de la page sont reprises sous chaque projecteur concerné, avec les mêmes mots : encadrées si
  l'adresse est à corriger, sans cadre si l'adresse est partagée avec un projecteur identique.
- Un appareil qui a plus de canaux que de rôles déclarés occupe plus de place que la feuille ne le
  dit. Vérifie dans sa notice, ou déclare tous ses canaux.
- Au-delà de 32 rôles (une guirlande de plus de dix ampoules), seuls les premiers et les derniers
  sont écrits.
- La feuille sort toujours en entier, même si une recherche est en cours à l'écran.

### Essayer un canal : la table lumière

*Déclarer → Table lumière* donne un fader par canal, sans rien construire. Elle sert à l'installation :
trouver quel projecteur répond à quelle adresse, essayer un canal, voir ce qui sort vraiment.

1. Choisis le périphérique en haut de la page.
2. Le **tableau** montre les 512 canaux en direct, de 0 à 255. Un trait gris sous une case : un projecteur
   est patché là. Touche une case pour aller à son fader.
3. Tire le rond d'un **fader** : la lumière suit. Seul le rond se saisit, pour qu'on puisse faire défiler la
   page au doigt sans rien allumer. Un canal patché porte le nom du projecteur et le rôle : `PAR Cour red`.
4. **Rendre la lumière d'avant** remet les canaux que tu as changés, encadrés en jaune, à leur valeur d'avant.

Dans le champ de recherche, tape un numéro de canal, ou un bout de nom et de rôle (`cour red`). **Entrée** mène au
fader ; les flèches du clavier le règlent, **Début** le met à 0 et **Fin** à 255.

**Ce que la table laisse derrière elle.** Quitter la page, ou la perdre, ne change pas la lumière : tes valeurs
restent. En revenant, sur cet écran ou un autre, tu peux encore rendre la lumière d'avant, tant que le serveur
n'a pas redémarré. La liste des périphériques dit sur lesquels il reste des canaux changés.

**Avec le reste de la régie :**

- **Le dernier geste gagne.** Un pad, un fader ou une mémoire qui règle un canal changé ici le reprend.
  *Rendre la lumière d'avant* n'y touche alors plus.
- **Un fondu ou un effet en cours** te laisse le canal que tu prends et continue sur les autres. Le rendre
  l'amène là où le fondu l'emmenait, ou à sa valeur d'avant l'effet.
- **Le général** baisse aussi ce qui vient d'ici. Le chiffre en gras est ce qui sort. S'il est jaune, le
  fader est plus haut, et sa valeur est écrite à côté.
- **Le mode aveugle** ne retient pas la table : ce que tu bouges sort vraiment, et la page le rappelle.
- **Les mémoires** ne retiennent rien de ce que tu fais ici : un essai ne se retrouve pas dans la prochaine
  que tu enregistres. Pour préparer une mémoire, suis plutôt *Le geste d'une console*, ci-dessous.
- **Le verrou de spectacle** ne bloque pas la table.

Le tableau montre ce que padloom2 envoie, pas ce que les projecteurs reçoivent : un câble débranché ne s'y
voit pas.

### Retrouver la lumière après un redémarrage

Si padloom2 s'arrête en plein spectacle (l'ordinateur redémarre, le programme se ferme), il repart sans savoir
quelle lumière était en place. Il n'envoie rien, donc la plupart des boîtiers gardent la dernière. Mais au premier
pad touché, tout ce que ce pad ne règle pas s'éteint.

1. **Avant de toucher un pad**, ouvre *Déclarer → Table lumière*. Un encadré dit de quand date la lumière d'avant,
   combien de canaux étaient allumés, et où était le général.
2. **Remettre cette lumière** la rend d'un coup, sur tous les périphériques, avec son général.

Rien ne part tant que tu n'as pas appuyé. **Écarter** oublie ce qui est proposé, après confirmation. Les deux
marchent quand le [spectacle est verrouillé](#verrouiller-le-spectacle).

| | |
|---|---|
| Tu as déjà touché un pad | la lumière d'avant est toujours proposée. La remettre éteint ce que tu as allumé depuis sur ses périphériques, et arrête les fondus et les effets qui y tournent |
| L'arrêt a eu lieu pendant un fondu | la lumière revient là où le fondu allait |
| Un effet tournait | il ne repart pas : ses canaux reviennent à leur valeur d'avant l'effet. Relance-le par son pad |
| padloom2 s'est arrêté plusieurs fois | la lumière la plus récente est en tête, les plus anciennes sont repliées dessous. Il en garde cinq |
| Un arrêt normal, en fin de soirée | la dernière lumière est proposée le lendemain : regarde la date. Un noir avant d'éteindre, et cet arrêt-là ne propose rien |
| Un périphérique a été supprimé depuis | il est ignoré, les autres reviennent |
| Un boîtier USB est débranché | les autres reviennent, la page dit lequel manque, et la lumière reste proposée pour recommencer |

La lumière est notée chaque seconde : un geste fait juste avant l'arrêt peut manquer. La date, elle, est juste à une
minute près.

Seule la lumière revient. Les faders de submaster repartent de zéro : le premier que tu bouges reprend les canaux de
sa mémoire. La conduite, le son et l'écran du public sont à remettre toi-même.

### Le geste d'une console

1. **Sélectionner** — un pad avec le bloc **Sélection projecteurs** désigne un ou plusieurs
   projecteurs. Le mode **bascule** en fait un interrupteur : un appui l'ajoute à la sélection, un
   second l'en retire, donc tu en tiens autant que tu veux. Pose un bloc **Éclairer les pads de
   sélection** derrière pour voir lesquels sont en service : les sélectionnés gardent leur pleine
   couleur, les autres passent en veilleuse, à l'écran comme sur le contrôleur.
2. **Régler** — un banc de faders avec le bloc **Régler des projecteurs**, la liste de projecteurs
   laissée **vide**, applique la valeur du fader au rôle demandé sur chacun des projecteurs
   sélectionnés. Huit faders suffisent donc à régler n'importe quel projecteur.
3. **Enregistrer** — un pad **Enregistrer une mémoire** capture les seuls canaux que tu as touchés
   depuis le dernier enregistrement. La lumière en sortie ne bouge pas.
4. **Rappeler** — un pad **Rappeler une mémoire** renvoie ses valeurs, avec un fondu si tu en
   règles un.
5. **Changer de mode** — un pad **Changer de vue** bascule le contrôleur physique d'une vue à
   l'autre. Les mêmes boutons changent de sens sans qu'on reconfigure quoi que ce soit.

La vue d'exemple *Pupitre lumière* réunit ces gestes et ceux des sections suivantes : choisir, régler, préparer en aveugle,
repérer, corriger, enregistrer et rappeler douze mémoires ([la fiche](packs/exemples.md)).

### Régler une mémoire à l'écran

*Déclarer → Mémoires* montre toutes les mémoires du projet. Sous chaque nom, une pastille par projecteur donne sa
couleur et son intensité : on reconnaît une mémoire sans la rappeler.

1. Clique sur une mémoire, ou sur **Nouvelle mémoire**.
2. Règle l'**intensité** de chaque projecteur avec son curseur, et sa **couleur** avec le petit rectangle, à droite.
3. Clique sur **Enregistrer**. Tant que tu ne l'as pas fait, rien ne change pour les pads. **Annuler les
   changements** revient à la mémoire telle qu'elle était.

**Éteint, ou ne change pas ?** Ce sont deux choses différentes :

| Le projecteur est | Quand tu rappelles la mémoire |
|---|---|
| dans **Réglés par cette mémoire**, à *Éteint* | il s'éteint |
| dans **Ne changent pas quand on la rappelle** | il garde la lumière qu'il avait |

La croix au bout de la ligne fait passer un projecteur de la première liste à la seconde. Un clic sur son nom l'y
ramène, éteint. Pour une mémoire qui décide de toute la lumière, clique sur **Tout ajouter, éteint**, puis monte
ce que tu veux voir.

**Voir le résultat.** Coche **Voir sur les projecteurs pendant que je règle** : les projecteurs suivent tes gestes.
La lumière d'avant revient quand tu décoches, quand tu quittes la page, ou si elle se ferme. Un projecteur repris
entre-temps par un pad ou un fader reste à ce pad. Le mode aveugle n'y change rien : l'essai sort vraiment.

**Prendre la lumière en place** remplit la mémoire avec ce qui est allumé à cet instant, projecteurs éteints
compris. Général baissé, elle retient tes valeurs, pas la lumière assombrie.

À savoir :

- **Autres réglages**, sous un projecteur, donne ce que l'intensité et la couleur ne règlent pas : le blanc, l'UV, le
  stroboscope, l'orientation d'une lyre… Une case décochée veut dire « ne change pas ».
- **Choisir une couleur éteint le blanc et l'ambre** d'un projecteur qui en a : ils la délaveraient. Remonte-les
  ensuite dans **Autres réglages**.
- **Une guirlande** se règle d'un bloc : l'intensité garde la couleur de chaque ampoule, choisir une couleur la donne à
  toutes.
- **Dupliquer** part d'une mémoire proche. La copie n'est rappelée par aucun pad tant que tu ne l'as pas choisie dans
  un bloc.
- **Une mémoire corrigée ailleurs** pendant que tu la règles, par un pad ou dans le simulateur, garde les deux
  changements. Sur un même canal, c'est le tien qui reste.
- **Canaux sans projecteur** apparaît quand la mémoire règle des canaux qui ne sont plus à aucun projecteur, parce
  qu'il a été supprimé ou qu'il a changé d'adresse. Ils sont gardés tant que tu ne les retires pas.
- **Spectacle verrouillé**, tu peux regarder et essayer, pas enregistrer.

### Rappeler une mémoire avec deux temps

La face monte en 2 secondes pendant que le contre s'éteint en 6 : un seul fondu ne sait pas le faire. Pose un bloc
**Rappeler une mémoire (montée et descente)**, choisis la mémoire, règle **Montée** sur 2 et **Descente** sur 6.

| Tu veux | Bloc |
|---|---|
| tout change dans le même temps, ou d'un coup | **Rappeler une mémoire** |
| ce qui s'allume et ce qui s'éteint n'ont pas le même temps | **Rappeler une mémoire (montée et descente)** |

La mémoire est la même pour les deux blocs, et ils font la même chose en mode aveugle : elle est préparée, la
lumière ne bouge pas, et les deux temps ne servent pas. C'est le fondu de *Aveugle : appliquer et sortir* qui compte.

À savoir :

- **Monter ou descendre se décide à l'appui**, canal par canal : la valeur de la mémoire est comparée à celle
  demandée juste avant. Général baissé, c'est toujours la valeur demandée qui compte, pas la lumière assombrie.
- **Un temps à 0** : ce côté change d'un coup, l'autre fond.
- **Le bloc dure le plus long des deux temps**, même si rien ne descend ou ne monte ce jour-là. Ce qui est branché
  sur `success` part donc toujours au même moment.
- **Un canal repris en route** par un pad, un fader ou une autre mémoire s'arrête là, les autres vont au bout. Si tout
  est repris, ou après un *Panic*, ce qui est branché sur `success` ne part pas. Bouger le général n'arrête rien.
- **Si un fondu est déjà en cours**, le canal part de là où il est : pris à mi-chemin d'une montée, il peut avoir à
  redescendre.
- **Si un effet tourne sur le canal**, l'effet le lâche et le canal part de sa valeur à cet instant. D'une fois sur
  l'autre, il peut donc monter ou descendre. Pour un temps sûr, donne la même valeur aux deux.
- **Un canal changé à la table lumière** part de la valeur de la table, et la table ne le tient plus.
- **Une couleur ou un mouvement se partage aussi** : passer du rouge au bleu fait monter le bleu sur un temps et
  descendre le rouge sur l'autre, et une lyre peut finir son `pan` avant son `tilt`. Pour une couleur ou une position
  qui arrive d'un bloc, prends *Rappeler une mémoire*.

### Corriger une mémoire

Une mémoire est presque bonne, un seul projecteur est à reprendre :

1. Rappelle la mémoire.
2. Retouche le projecteur, avec un fader **Régler des projecteurs** ou **Régler le Nième rôle de la
   sélection**. Ce sont les seuls blocs qui comptent comme une retouche.
3. Appuie sur un pad **Corriger une mémoire**, réglé sur cette mémoire.

Deux blocs écrivent dans une mémoire qui existe déjà. Prends le bon :

| Tu veux | Bloc | Ce que tu n'as pas touché |
|---|---|---|
| reprendre un projecteur, garder le reste | **Corriger une mémoire** | reste dans la mémoire |
| refaire la mémoire en entier | **Enregistrer dans une mémoire** | disparaît de la mémoire |

> ⚠️ Si tu rappelles une mémoire, retouches un projecteur, puis utilises *Enregistrer dans une mémoire*, il ne
> reste que ce projecteur dedans.

À savoir :

- **Pour abandonner une retouche, rappelle la mémoire.** Une retouche ne compte que si sa valeur est encore en
  place : reprise depuis par une mémoire, un autre fader ou *Panic*, elle n'entre pas dans la correction.
- **Un projecteur que la mémoire n'avait pas y est ajouté** s'il est retouché. Si tu en as réglé d'autres avant
  de commencer, passe d'abord par un pad **Oublier les canaux touchés**.
- **Une retouche sert une fois.** Corriger oublie les canaux touchés, comme un enregistrement. La lumière, elle,
  ne bouge pas.
- **Rien n'a été retouché, ou la mémoire a été supprimée** : rien ne change, et le bloc sort par `error`. Le
  Player ne l'affiche pas : branche un bloc Couleur du widget sur `success` et un autre sur `error` pour le voir.
- **Pendant un fondu** : une retouche en fondu est retenue à sa valeur d'arrivée. Les canaux qui bougent parce que
  la mémoire arrive ne comptent pas.
- **Général baissé** : la mémoire retient ta valeur, pas la valeur assombrie. Pareil pour une mémoire jouée par un
  submaster : retouche-la submaster à fond, sinon ta valeur sera baissée à son tour.
- **En mode aveugle** : la mémoire change tout de suite, la lumière non. *Aveugle : annuler et sortir* ne défait
  pas la correction.
- **La table lumière** ne corrige rien : ses essais n'entrent dans aucune mémoire.
- **Une correction ne s'annule pas.** Les valeurs d'avant se remettent dans *Déclarer → Mémoires*
  ([régler une mémoire à l'écran](#régler-une-mémoire-à-lécran)).

### Les faders qui suivent la sélection

Un fader réglé sur « rouge » ment dès qu'on sélectionne un projecteur qui n'a pas ce rôle — un
laser a pan, tilt, zoom. Deux blocs règlent ça : **Régler le Nième rôle de la sélection**
vise le rôle par son rang plutôt que par son nom, et **Afficher les rôles de la sélection**, posé
juste après une sélection, écrit sur chaque fader le rôle qu'il règle vraiment et donne au pad du
dessus la couleur de ce rôle.

### Le mode aveugle

Un pad **Entrer en mode aveugle**, et tant qu'il est actif, les faders et les rappels de mémoire
ne changent plus la lumière : ils ne touchent qu'un état de travail. Tu prépares un état et tu
**l'enregistres** sans que ça se voie en salle.

**Aveugle : appliquer et sortir** envoie ce que tu as préparé, avec un fondu si tu veux, le même pour
tous tes périphériques DMX ;
**Aveugle : annuler et sortir** l'oublie. Pour savoir où tu en es, mets un bloc Couleur du widget
sur la sortie `blind` du premier et un autre sur `live` des deux autres. Le mode se perd au
redémarrage du serveur.

### Repérer un projecteur

**Highlight — Allumer la sélection à fond** met les projecteurs sélectionnés en pleine lumière
blanche pour les repérer d'un coup d'œil ; **Rendre la lumière d'avant** remet ce qu'il y avait.
Ça ne touche pas à ce que tu es en train de préparer, donc ça n'entre pas dans une mémoire
enregistrée, et ça marche aussi en mode aveugle.

### Les submasters

Un fader avec le bloc **Submaster (niveau d'une scène)** règle de 0 à 100 % l'intensité d'une
mémoire.

Plusieurs submasters se **mélangent** : chaque canal prend la plus haute des valeurs demandées —
une mémoire rouge et une mémoire bleue montées ensemble donnent du violet. Seuls les canaux
d'intensité (dimmer, rouge, vert, bleu, blanc, ambre…) sont mis à l'échelle ; un canal comme
`mode`, `pan` ou `tilt` prend la valeur de la mémoire telle quelle tant que le fader n'est pas à
zéro.

Le **Panic** remet tous les niveaux à zéro.

**Un fader de submaster ou de général montre son vrai niveau** dès que la vue s'ouvre, et se déplace si un
pad à valeur fixe ou un Panic change ce niveau. Conditions : le bloc est relié directement au Déclencheur,
ou à la sortie `passed` d'une [Reprise douce](#éviter-quun-fader-fasse-sauter-la-lumière), et le fader ne règle qu'un seul niveau. Sinon, il s'affiche à mi-course jusqu'au premier mouvement. Deux
faders du même niveau, sur deux écrans, ne se suivent pas pendant le geste : le second se recale quand on
rouvre sa vue.

### Les effets

Un effet anime des canaux en continu : une respiration, un chenillard, un scintillement. Il porte
un **nom**, et c'est par ce nom qu'on l'arrête — relancer le même nom remplace l'effet en cours.

Posé sur un pad, il tourne jusqu'à un bloc **Arrêter l'effet** ou un Panic. Posé dans une
séquence, il dure le temps de son bloc. Un autre envoi sur un de ses canaux — un fondu, une
mémoire — lui prend la main sur ce canal.

Un boîtier DMX USB débranché n'arrête pas l'effet : il continue sur les autres périphériques, et revient sur le
boîtier dans la seconde qui suit son rebranchement.

### Le simulateur lumière

Une image 3D d'un petit plateau éclairé — projecteurs, guirlandes, personnages et décor —,
mémoire par mémoire. Elle sert à montrer une intention de lumière à un metteur en scène avant
d'être en salle, puis à lui montrer en direct ce que joue la console.

C'est le pack `simu`, à part du pack `dmx` : l'un peut être là sans l'autre.

#### Ouvrir le simulateur

Menu **Construire → Simulateur**.

**Un projet padloom2 est un spectacle.** La page ouvre le spectacle du projet choisi dans la
barre du haut ; changer de projet change de spectacle. La première fois, le spectacle d'un
projet est **vide** : un plateau nu de 8 m sur 6, sans projecteur ni décor, et une mémoire à
remplir, *Mémoire 1*. Le simulateur rouvre sur la dernière mémoire que tu as choisie.

À l'ouverture, un message *Préparation de la 3D…* s'affiche une seconde ou deux, plus longtemps
sur un ordinateur ancien : la page ne répond pas pendant ce temps, c'est normal.

La page est bâtie comme l'éditeur de vues :

| Où | Ce qu'il y a |
|---|---|
| **la barre**, en haut | **← Construire**, **Plan \| Vue 3D**, le menu **Salle**, **Annuler**, **Rétablir**, **Versions**, **Exporter…**, **Direct ↗** |
| **Éléments**, à gauche | ce que tu poses sur le plateau (voir plus bas). **Rechercher** filtre la liste |
| **au centre** | le plan de feu ou la Vue 3D, et dessous la rangée **Mémoires** |
| **l'inspecteur**, à droite | il n'apparaît que quand quelque chose est choisi : un projecteur, une guirlande, un personnage ou un élément de décor, une mémoire, ou le plateau |

**Tout s'enregistre tout seul.** Si un enregistrement échoue, un bandeau rouge *Non enregistré*
dit pourquoi — un réglage refusé, le serveur arrêté. **Annuler** et **Rétablir** (ou ⌘Z et ⇧⌘Z)
reviennent un geste en arrière ou en avant : un curseur qu'on fait glisser compte pour un seul
geste.

Tout ce que fait le simulateur — le spectacle, ses versions, ses images — est rangé dans le
projet. **Exporter** le projet (page *Projets*) l'emporte donc entier : celui qui l'importe sur
sa machine rouvre le simulateur exactement comme tu l'as laissé.

Il faut un navigateur récent qui sache faire de la 3D (Chrome, Safari, Firefox). L'image est
d'abord un peu granuleuse puis s'adoucit en une seconde : c'est normal, elle s'affine image
après image, et le calcul s'arrête dès qu'elle est stable.

#### Poser des éléments

La palette **Éléments**, à gauche, a quatre familles :

| Famille | Ce qu'il y a |
|---|---|
| *Lumière* | PC, PAR 64, Découpe, PAR LED, Guirlande |
| *Plateau* | Personnage, Table, Chaise, Praticable, Tête de rhinocéros ; dessous, **Importer un objet 3D…** |
| *Personnages et décor* | ceux du spectacle qui ne sont pas posés dans la mémoire choisie |
| *Déjà dans le projet* | les projecteurs du projet que le plan ne montre pas encore, avec leur univers et leur adresse |

| Geste | Effet |
|---|---|
| **toucher** un élément | il est ajouté ; un élément de *Personnages et décor* revient à sa dernière place dans cette mémoire |
| le **glisser** sur le plan | il se pose là où tu le lâches ; un projecteur de *Déjà dans le projet* s'accroche là |
| le **glisser** sur la Vue 3D | comme le toucher : il est ajouté à sa place de départ, au-dessus du plateau ou au sol. Pour choisir l'endroit, passe par le plan |

Un personnage ou un élément de décor ajouté n'est posé que dans la mémoire choisie : dans les
autres, il attend sous *Personnages et décor*. Un projecteur, lui, est accroché pour tout le
spectacle.

#### Importer un objet 3D

Pour un fauteuil, un arbre ou un personnage que la palette n'a pas, **Importer un objet 3D…**
prend un fichier **`.glb`** : le format d'objet 3D que proposent la plupart des bibliothèques de
modèles, et que les logiciels de dessin 3D savent enregistrer.

1. Touche **Importer un objet 3D…** et choisis le fichier. L'objet se pose sur le plateau, dans la
   mémoire choisie, sous le nom du fichier.
2. S'il est couché ou à l'envers, touche **Basculer** (un quart de tour vers l'avant) ou
   **Pencher** (sur le côté), dans l'inspecteur, jusqu'à ce qu'il soit droit.
3. Vérifie sa **Taille** : c'est sa plus grande dimension, en mètres. L'objet arrive à la taille
   écrite dans son fichier. Certains fichiers se trompent d'unité : au-dessous de 5 cm ou au-dessus
   de 20 m, l'objet est ramené à 1,7 m, un message le dit, et c'est à toi de la régler.

Ensuite il se place, se tourne et se range par mémoire comme une chaise ou un personnage. Pour en
poser deux, importe le fichier deux fois : il n'est gardé qu'une fois.

Le simulateur ne garde que la **forme** et les **couleurs unies**. Un objet dont le bois ou le
tissu est une image (une *texture*) arrive en gris : choisis sa couleur dans l'inspecteur. Un
personnage animé reste dans sa pose de départ, sans choix de posture.

| Message | Que faire |
|---|---|
| *Fichier trop lourd* (plus de 10 Mo), *Modèle trop détaillé* (plus de 200 000 triangles) | prendre une version allégée, souvent appelée « low poly », ou aux textures plus petites |
| *Ce modèle est compressé* | l'ouvrir dans un logiciel 3D et l'exporter en `.glb` sans compression |
| *Ce fichier n'est pas un modèle .glb*, *incomplet*, *abîmé* | le télécharger de nouveau, au format `.glb` (pas `.gltf`, `.obj` ni `.fbx`) |

Les objets importés partent avec l'export du projet, et avec le fichier `.json` du spectacle.

#### Le plan et la Vue 3D

**Plan | Vue 3D**, dans la barre, bascule entre le plan de feu vu de dessus et l'image 3D. Les
deux montrent la mémoire choisie.

Le **plan de feu** montre accroches, faisceaux, numéros, guirlandes (une pastille par ampoule)
et éléments. Il s'ouvre cadré sur le plateau et ce qui est accroché autour.

| Geste, sur le plan | Effet |
|---|---|
| Molette, ou pincer | zoomer, autour du point sous le pointeur ; les noms gardent leur taille |
| **−** et **+**, en bas à droite | dézoomer, zoomer, autour du centre |
| Glisser le vide | déplacer le plan |
| **Tout voir**, ou double-cliquer le vide | recadrer sur tout : le plateau, les faces en salle, les guirlandes |
| Toucher un projecteur, un élément ou une guirlande | le choisir |
| Glisser un projecteur, sa visée (la croix) ou une guirlande | déplacer l'accroche, la visée, la guirlande entière |
| Choisir une guirlande, puis glisser un de ses **deux ronds** | déplacer ce bout seul : la guirlande s'allonge, se raccourcit ou pivote (la hauteur des bouts se règle dans l'inspecteur) |
| Glisser un personnage ou un objet | le déplacer, dans la mémoire choisie |
| Toucher le vide | ne plus rien choisir |

| Geste, en Vue 3D | Effet |
|---|---|
| Glisser un projecteur (son numéro) | le viser : sa tache suit le pointeur, au sol ou sur le fond |
| Glisser ailleurs, même depuis un personnage ou un objet | tourner autour du plateau |
| Pincer, ou la molette | se rapprocher, s'éloigner |
| Toucher un numéro de projecteur, un personnage ou un objet | le choisir |
| Toucher une ampoule | l'ajouter à la sélection de sa guirlande, ou l'en retirer |

En Vue 3D, seule la visée d'un projecteur se règle à la souris. Les personnages et le décor ne
s'y déplacent pas : choisis-les, puis règle leur **place** et leur **orientation** dans
l'inspecteur, ou glisse-les sur le plan. L'accroche d'un projecteur se règle dans l'inspecteur
ou sur le plan.

**Choisir ce qui est sous le pointeur.** La règle est la même sur le plan et en Vue 3D :

- toucher un objet le choisit, et l'inspecteur s'ouvre sur lui ;
- quand plusieurs objets sont sous le pointeur, le plus proche gagne ;
- à égalité, en Vue 3D le personnage passe devant ; sur le plan, le projecteur ;
- re-cliquer au même endroit prend l'objet suivant dessous, et ainsi de suite en boucle.

#### L'inspecteur

Il sépare toujours deux choses : en haut, ce qui vaut pour **tout le spectacle** ; sous
**Dans** *nom de la mémoire*, ce qui change **d'une mémoire à l'autre**.

| Choisi | En haut (tout le spectacle) | Dans la mémoire choisie |
|---|---|---|
| **un projecteur** | nom, univers, adresse, gélatine, ouverture, accroche et visée (en mètres) ; sous **Appareil**, le type, la netteté, les couteaux, la rotation | le **niveau** ; la **couleur** d'un PAR LED |
| **une guirlande** | nom, univers, adresse, nombre d'ampoules, flèche, points d'accroche côté jardin et côté cour | ses **ampoules** (voir plus bas) |
| **un personnage ou un élément** | nom, couleurs (haut et bas pour un personnage), dimensions d'un praticable, taille de la tête ou d'un objet importé, **Basculer** et **Pencher** pour redresser celui-ci | posture d'un personnage (debout, en robe, bras levés, assis, prostré), place, orientation, **Même place partout**, **Retirer de cette mémoire** |
| **une mémoire** | — | sa fiche (voir *Les mémoires*) |
| **le plateau** (*Salle → Plateau…*) | dimensions, sol, fond, brouillard | — |

Le projecteur choisi a aussi **Solo** (lui seul allumé, à l'écran seulement), **Miroir** (une
copie symétrique jardin / cour) et **Supprimer**.

La place d'un personnage ou d'un objet est propre à chaque mémoire : le déplacer dans l'une ne
le déplace pas dans les autres. **Même place partout** le met à cette place dans toutes.

**Les ampoules d'une guirlande.** Choisis la guirlande : la grille de ses ampoules permet d'en
choisir une, plusieurs, **Toutes**, **1 sur 2** ou **Inverser**, puis leur niveau (**0**,
**100**, **Irrégulier**) et leur couleur. Chaque ampoule a sa couleur dans chaque mémoire ; la
couleur donnée à la guirlande ne sert que pour une ampoule à qui la mémoire n'en donne pas.

#### Le patch : un projecteur du simulateur est un projecteur du projet

Chaque projecteur posé dans le simulateur **est** un projecteur du projet, celui que tu vois dans
*Déclarer → Projecteurs* et que tes vues font jouer. Son nom, son univers et son adresse sont les
mêmes des deux côtés : change l'adresse ici, elle a changé dans Projecteurs ; change-la dans
Projecteurs, le simulateur la montre en deux secondes. Rien à recopier, aucun bouton.

| Tu fais, dans le simulateur | Dans le projet |
|---|---|
| **ajouter** un PC, un PAR 64, une découpe | un projecteur d'un canal (`dimmer`), au premier canal libre de l'univers |
| **ajouter** un PAR LED | un projecteur de trois canaux : rouge, vert, bleu (`red`, `green`, `blue`), sans intensité |
| **Miroir** | un projecteur de plus, à l'adresse libre suivante |
| changer le **type** | les canaux suivent (un PC devenu PAR LED prend rouge, vert, bleu) |
| changer l'**univers** ou l'**adresse** | le même changement |
| **Supprimer** | rien : le projecteur reste dans le projet, et revient sous *Déjà dans le projet* |

Le simulateur ne garde pour lui que ce qui sert au dessin : l'accroche, la visée, l'ouverture,
la netteté, les couteaux, la gélatine et le type d'appareil.

**Un projecteur déjà déclaré dans le projet** (tu reproduis ce qui est accroché dans la salle)
apparaît sous *Déjà dans le projet* : touché, il s'accroche au-dessus du plateau, à viser
ensuite ; glissé, là où tu le lâches. S'il a rouge, vert et bleu, il devient un PAR LED ; s'il a
des canaux par ampoule, une guirlande.

**Un autre mode DMX.** Si ton appareil n'a pas trois canaux rouge, vert, bleu (un modèle
multi-canaux, avec intensité, blanc, stroboscope…), règle ses canaux dans *Déclarer →
Projecteurs* : le simulateur les garde, même si tu changes son type. Un PAR LED que le
simulateur avait créé avec quatre canaux (intensité, rouge, vert, bleu) est ramené à trois à
l'ouverture de la page, et ses mémoires suivent : chaque couleur y est multipliée par
l'intensité, la lumière jouée ne change pas. Une mémoire ne retient, dans le simulateur, que les
canaux qu'il sait dessiner (intensité, rouge, vert, bleu) ; l'export *Niveaux DMX* suppose, lui,
la disposition par défaut.

**Hors patch.** Un projecteur qui n'est pas dans le projet est marqué *hors patch* : rien ne lui
est envoyé. C'est le cas de ceux posés quand le projet n'a encore aucun univers DMX, et de ceux
dont tu as supprimé le projecteur dans Projecteurs — ils gardent leur place, leurs réglages et
leur dernière adresse. **Mettre au patch**, dans l'inspecteur, l'ajoute au projet à cette adresse.

**Commencer sans matériel DMX.** Rien n'oblige à déclarer un univers pour concevoir une lumière :
pose les projecteurs, compose les mémoires, sors les images. Le jour où tu as un boîtier, déclare
son univers dans *Périphériques* : un bouton **Tout mettre au patch** apparaît au bas de la palette
*Éléments*, avec le nombre de lumières concernées. Il les ajoute toutes au projet, à leurs
adresses, et les mémoires du simulateur deviennent celles du projet.

**Une adresse partagée.** Quand deux appareils se partagent un circuit DMX, une **pastille
rouge** le signale sur chacun : sur son symbole au plan (au départ d'une guirlande), et à côté
de son **Adresse** dans l'inspecteur, où le survol nomme l'autre appareil (*Partagée avec
Guirlande avant*). Change l'adresse de l'un : la pastille disparaît des deux.

**Une guirlande** est, elle aussi, un projecteur du projet, de catégorie *Guirlande* : **trois
canaux par ampoule**, rouge, vert, bleu, à la suite (une guirlande de 16 ampoules prend 48
canaux). Ses canaux s'appellent `red_1`, `green_1`, `blue_1` pour la première ampoule, `red_2`…
pour la deuxième, jusqu'à `blue_16` : à la console, tu la règles entière ou ampoule par ampoule.

| | |
|---|---|
| ajouter une **Guirlande** | la crée dans le projet, au premier canal libre de l'univers |
| changer le nombre d'ampoules | réécrit ses canaux, à la même adresse de départ |
| **Mettre au patch** une guirlande hors patch | la crée à son adresse si ces canaux sont libres, sinon au premier canal libre (une guirlande d'un ancien fichier comptait un canal par ampoule) |
| supprimer la guirlande ici | elle reste dans Projecteurs ; *Déjà dans le projet* la refait guirlande |

#### Les mémoires

**La rangée Mémoires**, sous le plan ou la Vue 3D, a une puce par mémoire, dans l'ordre du
spectacle, avec son numéro ; `+1` dit qu'elle a une variante de plus. Toucher une puce montre
cet état sur le plan et en 3D (sans fondu) et ouvre la **fiche** de la mémoire dans
l'inspecteur : nom, intention, fondu, exposition, variantes, niveaux de tous les projecteurs et
guirlandes, image de référence, **Comparer…**, **← →** pour la déplacer dans la suite,
**Dupliquer**, **Supprimer**.

| Geste | Effet |
|---|---|
| **+ Nouvelle**, au bout de la rangée | une mémoire **vide** au bout : tout à 0, guirlandes comprises, et personne sur le plateau |
| **Dupliquer**, dans la fiche | une copie telle quelle (niveaux, couleurs, qui est posé et où), rangée juste après |
| **← →**, dans la fiche | la déplace dans la suite, avec toutes ses variantes |
| **×**, sur la puce choisie | la supprime du spectacle, avec ses variantes ; **Annuler** la remet |
| **Supprimer**, dans la fiche | la retire du spectacle, ou seulement la variante affichée s'il y en a plusieurs |

Un spectacle garde toujours au moins une mémoire : quand il n'en reste qu'une, le × disparaît.

Dans la fiche, la ligne d'une guirlande a **un seul curseur** pour toutes ses ampoules : il
montre la plus forte, et les règle toutes ensemble en gardant leurs écarts — des ampoules à 80
et 40 % passent à 40 et 20 %. Pour les régler une à une, choisis la guirlande.

**Qui est sur le plateau.** Chaque mémoire a ses personnages et son décor posés, chacun à sa
place. Ceux du spectacle qui ne sont pas posés dans la mémoire choisie attendent dans
*Éléments*, sous **Personnages et décor** : glisse-en un sur le plan pour le poser là, ou
touche-le pour le poser à sa dernière place dans cette mémoire.
Dans l'inspecteur, **Retirer de cette mémoire** l'enlève du plateau : il retourne dans la liste.
Retirer n'est pas supprimer : il reste dans le spectacle et dans les autres mémoires.

**Variantes : gardée ou brouillon.** Une mémoire peut avoir plusieurs **variantes** (A, B…) :
la même scène éclairée autrement. Une seule est **gardée** (★) : c'est celle qui se jouera. Les
autres sont en **brouillon** : conservées, visibles et modifiables, mais jamais jouées. Elles se
règlent dans la fiche, sous *Variantes*.

| Geste | Effet |
|---|---|
| **+** après les variantes | copie la variante affichée sous la lettre suivante (B, C…) ; la copie naît en brouillon |
| **☆ Garder** (sur un brouillon) | elle devient la gardée (★), l'ancienne passe en brouillon |
| **Supprimer** la variante gardée | la variante suivante devient la gardée |

Le nom est celui de la mémoire : le changer le change pour toutes ses variantes. Une mémoire
sans variante est toujours gardée.

**Les mémoires du simulateur sont celles du projet.** Chaque puce de la rangée **est** une
mémoire du projet, celle que tes pads rappellent et que la conduite joue. Elle porte son nom, et
ses niveaux sont ceux réglés ici : rien à recopier, aucun bouton.

| Tu fais | Ce qui se passe |
|---|---|
| tu changes un niveau, la couleur d'un PAR LED ou une ampoule de guirlande dans le simulateur | la mémoire change, en deux secondes |
| tu changes la mémoire à la console (*Enregistrer dans une mémoire*, *Corriger une mémoire*) | le simulateur la montre, en deux secondes |
| tu renommes la mémoire, ici ou dans padloom2 | l'autre suit |
| **+ Nouvelle**, ou **Dupliquer** | une mémoire de plus dans le projet (vide, ou à l'image de celle dupliquée) |
| **☆ Garder** une variante | la variante **prend la place** de l'ancienne gardée, avec ses niveaux à elle : les pads qui rappelaient la mémoire jouent maintenant cette variante |
| tu supprimes une mémoire dans le simulateur | elle reste dans le projet |
| tu supprimes la mémoire dans padloom2 | le simulateur la garde ; **Recréer la mémoire**, dans sa fiche, la remet dans le projet |

Ce qui n'est pas dans la mémoire du projet :

- les **brouillons** : ils ne se jouent pas ;
- les projecteurs **hors patch**, et les canaux que le simulateur ne sait pas dessiner (pan,
  blanc, ambre…) : ceux qu'une mémoire a déjà, réglés à la console, y restent tels quels.

Il faut au moins un projecteur au patch pour que les mémoires arrivent dans le projet : un
spectacle encore *hors patch* n'en crée aucune.

**Le niveau d'un PAR LED.** S'il a un canal d'intensité, c'est lui qui porte le niveau et les
couleurs restent pleines. Sinon (trois canaux), le niveau est dans les couleurs : un orange à
50 % donne rouge 128, vert 64, bleu 0. Dans l'autre sens, le niveau est la plus forte des trois
couleurs, et la couleur ce qui reste une fois divisée par lui.

Un canal que la mémoire n'a pas vaut 0 dans le simulateur : si tu enregistres à la console avec
seulement la face touchée, le simulateur montre la face seule. Le simulateur, lui, écrit tout
dans la mémoire, éteints compris.

**L'intention et l'image de référence.** D'une salle à l'autre, le matériel change : ce qui reste
d'une mémoire, c'est ce qu'elle veut dire. Chaque mémoire garde donc deux choses pour être
refaite ailleurs :

- son **intention**, un texte libre, dans sa fiche ;
- son **image de référence** : **Garder l'image de référence**, dans sa fiche, calcule l'image
  (au cadrage du spectacle, avec son nom et son intention) et la range dans le projet. Elle
  s'affiche dans la fiche ; la toucher l'ouvre en grand. **Remplacer l'image de référence** en
  garde une nouvelle : c'est toujours la dernière qui s'affiche, les précédentes restent sous
  leur version.

**Comparer…**, dans la fiche, ouvre deux images côte à côte. Au départ, la mémoire choisie est
mise face à son image de référence, sinon à une autre de ses variantes, sinon à la mémoire
suivante ; chaque côté se change par son menu, puis **Comparer** calcule les deux images.
**Afficher celle-ci** ferme la fenêtre sur cette mémoire, en Vue 3D. Compte une seconde ou deux
par image.

#### Les listes Lumières

**Lumières**, en haut à droite du plan et de la Vue 3D, ouvre la liste des projecteurs et des
guirlandes. Le plan et la Vue 3D ont chacun la leur, et **aucune ne change le spectacle** : ni
les mémoires, ni ce que reçoit la console, ni les images exportées.

| | Sur le plan | En Vue 3D |
|---|---|---|
| Décocher une lumière | elle disparaît du plan : ni symbole, ni faisceau, ni numéro, et on ne peut plus la toucher | elle s'éteint à l'image, pour mieux regarder les autres |
| Tout d'un coup | **Tout afficher**, **Tout cacher** | **Tout rallumer** |
| Changer de mémoire | la liste reste | la liste reste |
| Recharger la page | la liste reste, sur cet ordinateur et pour ce projet | tout se rallume |

Le bouton porte le nombre de lumières décochées.

#### Les salles

Tu rejoues dans les mêmes salles, pas forcément les mêmes spectacles. Une **salle** est une fiche
rangée à part, commune à tous les projets : son plateau (dimensions, sol, fond), son accroche
(les projecteurs et les guirlandes, leur place, leur visée, leur gélatine) et leurs adresses.

Les fiches se déclarent dans **Déclarer → Salles**, comme les projecteurs. Chaque ligne dit le
plateau et le nombre de projecteurs et de guirlandes.

| Geste | Effet |
|---|---|
| **+ Ajouter** | une fiche neuve, copiée du spectacle du projet en cours : son plateau et son accroche. Donne-lui un nom, corrige le plateau si besoin, **Enregistrer** |
| **Modifier** | change le nom, les dimensions, le sol, le fond. **Reprendre l'accroche du spectacle** remplace l'accroche de la fiche par celle du spectacle en cours |
| **Supprimer** | retire la fiche ; les spectacles où elle a été posée gardent leur copie |
| **Rechercher** | filtre par nom |

Pour changer l'accroche d'une salle : pose-la dans un spectacle, corrige-la dans le simulateur,
puis **Modifier → Reprendre l'accroche du spectacle**.

Le menu **Salle** de la barre du simulateur montre la salle posée et la liste des fiches ; en
choisir une la **pose** : le spectacle prend une **copie** de la fiche, son plateau et son
accroche remplacent les siens. Corriger l'accroche ensuite ne change que le spectacle. Le même
menu ouvre **Plateau…**, pour régler le plateau du spectacle seul.

**Poser une salle**, dans l'ordre :

1. l'image de chaque mémoire gardée, dans la salle que tu quittes, devient son **image de
   référence** (son nom de fichier dit de quelle salle elle vient) ;
2. le spectacle est gardé en version (« avant salle … ») ;
3. les projecteurs et les guirlandes de la salle arrivent. Un projecteur ou une guirlande qui
   porte **le même nom** qu'avant reste le même projecteur du projet (à sa nouvelle adresse) et
   **garde ses niveaux** (et ses couleurs) dans chaque mémoire ; un neuf part éteint ; celui que
   la salle n'a pas est **retiré du projet** (la fenêtre de confirmation dit lesquels). Une fiche
   enregistrée avant que les guirlandes y entrent n'en a pas : le spectacle garde alors les
   siennes ;
4. chaque mémoire est **réécrite** sur la nouvelle accroche : les canaux de l'ancienne partent,
   ceux de la nouvelle prennent les niveaux réglés. Les canaux que le simulateur ne montre pas
   (une machine à fumée réglée à la console) restent.

Ce qui ne change pas : les mémoires (les pads qui les rappellent marchent toujours), leurs
**intentions**, le décor, les personnages et le cadrage.

**En arrivant**, ouvre **Comparer…** dans la fiche d'une mémoire : la mémoire dans la nouvelle
salle d'un côté, son image de référence (la salle d'avant) de l'autre. Refais-la jusqu'à
retrouver l'intention.

Piège : un niveau ne suit que **par le nom** du projecteur. Une salle qui appelle « Face 1 » ce
qu'une autre appelle « Face jardin » rallume tout à zéro. Renomme avant de poser si tu veux
garder les niveaux.

Les fiches de salle ne partent **pas** avec l'export d'un projet : elles restent sur la machine.
Le spectacle exporté emporte, lui, sa copie (plateau et accroche) et ses images de référence.
**Annuler** juste après avoir posé une salle remet l'ancienne accroche, mais ses projecteurs
retirés restent hors patch : pour revenir en arrière, pose plutôt l'autre salle.

#### Exporter…

**Exporter…** ouvre un assistant en trois étapes :

1. **Quoi** : *Dossier PDF* (une page par mémoire), *Images* (une image par mémoire), *Le
   spectacle* (le fichier `.json`, à rouvrir ailleurs, objets importés compris) ou *Niveaux DMX* ;
2. **Quelles mémoires** : toutes sont cochées, sauf les variantes en brouillon. Le spectacle
   saute cette étape ;
3. **Cadrage** : *Salle*, *Côté jardin*, *Plongée* ou *Cadrage actuel* (la Vue 3D telle que tu
   l'as tournée), avec un aperçu. Le spectacle et les niveaux DMX sautent cette étape.

Puis **Exporter**. Le spectacle et les niveaux DMX se téléchargent tout de suite. Les images et
le PDF se calculent — compte quelques secondes par mémoire —, puis **Télécharger** ; les
planches s'affichent dessous. Chaque planche fait 1920 × 1080, avec sous l'image le nom de la
mémoire, son intention et la mention « Image d’intention ». Chaque image ou PDF est aussi gardé
dans le projet, sous la version d'où il vient.

Le cadrage choisi devient **celui du spectacle** : l'assistant le propose d'abord la fois
suivante, les images de référence et la page Direct le suivent.

Les **niveaux DMX** sont rangés par adresse, guirlandes comprises : c'est pour une autre console.

#### Versions

**Versions**, dans la barre, ouvre la liste des versions du spectacle.

| Geste | Effet |
|---|---|
| **Garder cette version** | une copie datée du spectacle, avec un nom si tu veux (« Lecture mardi ») |
| **Renommer** | change ce nom après coup (Entrée pour valider, Échap pour renoncer) ; les images de la version restent avec elle et s'ouvrent depuis sa ligne |
| **Revenir** | la remet en place ; l'état d'avant est gardé en version, tu ne perds rien |
| **Importer un spectacle…**, en bas | remplace le spectacle par un fichier `.json`, y compris ceux du premier simulateur ; le spectacle d'avant est d'abord gardé en version (« avant import »), et **Annuler** le remet aussi |

Un export crée une version tout seul, pour qu'on sache toujours d'où vient une image envoyée.
Les versions et leurs images partent avec l'export du projet.

#### La page Direct ↗ : l'image suit la console

Le simulateur peut montrer, en direct, ce que padloom2 envoie aux projecteurs : un fondu joué
sur un pad se voit à l'écran au même moment qu'en salle.

1. Dans *Déclarer → Périphériques*, ajoute `127.0.0.1` à l'hôte de ton univers Art-Net, après
   l'adresse du vrai boîtier : `10.0.0.5, 127.0.0.1`. Sans boîtier, `127.0.0.1` seul suffit.
2. Dans le simulateur, touche **Direct ↗** : la page Direct s'ouvre dans un nouvel onglet.
   Elle a sa propre adresse, `/p/simu/direct` : tu peux la garder ouverte sur un autre écran,
   devant le metteur en scène.

La page Direct montre le plateau en Vue 3D, au cadrage du spectacle (celui choisi dans
*Exporter…*), sur tout l'écran. Elle n'est jamais vide :

- à l'ouverture, elle montre le dernier état reçu de la console, sinon la mémoire choisie dans
  le simulateur ;
- dès qu'un niveau arrive, l'image le suit, sans rien toucher ;
- quand plus rien n'arrive, l'image garde le dernier état ;
- si padloom2 redémarre, la page se reconnecte toute seule.

Les lumières viennent toujours de la console. **Qui est sur scène et où** vient de la mémoire
choisie : celle du simulateur à l'ouverture, puis celle que tu touches dans la **rangée des
mémoires**, en bas de l'écran (les variantes en brouillon n'y sont pas). Elle s'estompe quand
la souris n'est pas dessus. Choisir une mémoire dans le simulateur, sur le même ordinateur,
change aussi la page Direct.

L'image montre donc la mémoire choisie — ses personnages, son décor, son exposition — avec **les
niveaux et les couleurs reçus** à la place des siens, pour chaque projecteur et chaque ampoule
de guirlande au patch. Un projecteur *hors patch* garde ses niveaux, comme un projecteur dont
l'univers ne reçoit rien (un boîtier USB, par exemple).

À part la rangée des mémoires, un seul repère : le petit point en bas à gauche, à côté du nom
du projet. **Vert** : des niveaux arrivent (padloom2 en renvoie chaque seconde, même quand rien
ne bouge). **Gris** : rien n'arrive. Pour le plein écran du navigateur, **double-clique** sur
l'image ou tape **F**.

**Enregistrer ce qui joue** apparaît au bout de la rangée des mémoires du simulateur quand la
console envoie des niveaux : il en fait une mémoire neuve, *Direct* suivi de l'heure, avec les
personnages et le décor de la mémoire choisie.

**Un pad qui change aussi la scène.** Pour qu'un pad change à la fois la lumière et qui est
sur scène sur la page Direct, ajoute-lui un message au simulateur :

1. Dans *Déclarer → Périphériques*, ajoute un périphérique **OSC** : hôte `127.0.0.1`, port
   `9001`. Un seul suffit pour tous tes pads.
2. Dans le flow du pad, après le bloc **Rappeler une mémoire**, ajoute un bloc **Sortie OSC**
   vers ce périphérique, adresse `/simu/tableau`, argument le nom de la mémoire (`Nuit`).

Quand tu touches le pad, la console joue la mémoire et la page Direct pose ses personnages et
son décor. Le nom désigne la variante gardée ; un numéro marche aussi (`2` pour la deuxième
mémoire, à compter de 1, chaque variante pour une).

Le détail du format d'un spectacle est dans la fiche du pack.

---

## 12. L'écran de projection

Pack `projection`. Un vidéoprojecteur montre des images et des vidéos au public, et ce sont les pads
de ta vue qui les lancent : une affiche à l'entrée, des vagues au deuxième acte, le noir entre les deux.
Il peut aussi montrer ce que filme [une caméra](#projeter-la-caméra), et des [surtitres](#les-surtitres),
seuls ou par-dessus l'image. Si le vidéoprojecteur est posé de travers, [redresse
l'image](#redresser-limage).

**L'écran** est une page à part, `/p/projection/ecran`. Ce n'est pas un Player : elle n'a ni pad, ni
bouton, ni message, et le curseur de la souris ne s'y voit pas. Elle est noire tant qu'aucun pad ne lui
demande quelque chose. Quand le Player change de vue, l'écran ne bouge pas : le public ne voit rien de ce
que tu fais en régie.

### Préparer les images et les vidéos

*Déclarer → Projection* : **Importer images ou vidéos**, ou glisse-les sur la page. Ces fichiers sont
communs à tous les projets, comme les sons.

**Les images**

- Formats lus : **JPEG, PNG, WebP, GIF**, 30 Mo au plus. Un fichier d'un autre format (SVG, PDF, HEIC
  d'un iPhone) ou abîmé est refusé avec un message : exporte-le d'abord en JPEG ou en PNG.
- L'image est montrée **entière**, la plus grande possible, avec du noir autour si elle n'a pas les
  proportions de l'écran. Pour remplir l'écran, prépare-la à sa définition, souvent 1920 × 1080.

**Les vidéos**

- Formats lus : **MP4, WebM, MOV**, 2000 Mo au plus. Le plus sûr est un **MP4 en H.264 avec un son
  AAC** : c'est ce que tous les navigateurs lisent. L'extension ne dit pas tout : un `.mov` ou un
  `.mp4` en HEVC (les iPhone récents), en ProRes ou en AV1 ne passe que sur certains ordinateurs.
  AVI, MKV, WMV : à convertir d'abord.
- À l'import, padloom2 essaie d'ouvrir la vidéo dans ton navigateur et te prévient s'il n'y arrive pas.
  L'essai qui compte reste celui sur l'ordinateur qui projette, avec le navigateur du spectacle.
- Comme une image, la vidéo est montrée **entière**, avec du noir autour si besoin.
- Elle est lue au fur et à mesure, jamais chargée d'un bloc : une vidéo longue ne pose pas de problème
  à l'ordinateur. Sur un second ordinateur, préfère un **câble réseau** au wifi.
- Dans la bibliothèque, les vidéos se lisent sur place, son coupé au départ.

**Dans les deux cas**

- Un fichier du même nom qu'un autre ne le remplace pas : il arrive sous un autre nom.
- **Supprimer** un fichier le retire pour tous les projets. S'il est à l'écran à ce moment-là, il y
  reste, mais recharger la page ne le ramènerait pas.

### Ouvrir l'écran

**Le vidéoprojecteur est branché sur l'ordinateur de régie.** Règle le système pour qu'il *étende* le
bureau au lieu de le recopier. Dans *Déclarer → Projection*, clique **Ouvrir l'écran ↗**, détache
l'onglet dans sa propre fenêtre et glisse-la sur le vidéoprojecteur. Clique dedans, puis tape **F** (ou
double-clique) pour le plein écran. Pour en sortir : **F** encore, ou **Échap**.

**Le vidéoprojecteur est sur un second ordinateur du même réseau.** Ouvre un navigateur sur cet
ordinateur, avec l'adresse que tu utilises pour la régie suivie de `/p/projection/ecran`, par exemple
`http://192.168.1.20:8000/p/projection/ecran`, puis **F**.

Avant l'arrivée du public :

- passe en plein écran assez tôt : le navigateur affiche quelques secondes un message qui dit comment
  en sortir ;
- coupe la **mise en veille** et l'économiseur d'écran de l'ordinateur qui projette. La page les
  empêche elle-même sur l'ordinateur de régie ouvert en `localhost` ; sur un second ordinateur, le
  navigateur ne lui en donne pas le droit ;
- **clique une fois dans la page**, même si elle est déjà en plein écran : sans cela, les vidéos
  jouent sans leur son (voir [le son](#le-son-dune-vidéo)) ;
- ne laisse pas l'écran derrière une autre fenêtre ni dans un onglet en arrière-plan : un navigateur ne
  charge pas une vidéo dans une page qu'on ne voit pas ;
- lance chaque image et chaque vidéo une fois. La première fois, l'écran télécharge l'image, ce qui
  peut prendre un moment en wifi. Ensuite il la garde.

### Redresser l'image

Un vidéoprojecteur posé sur le côté, trop haut ou trop bas ne donne pas un rectangle mais un
**trapèze** : un bord plus grand que l'autre. Tu le corriges en amenant les quatre coins de l'image sur
les quatre coins de l'écran de la salle. Tout ce qui est projeté suit : images, vidéos, caméra, surtitres.

1. Règle d'abord ce qui peut l'être sur l'appareil : sa place, le zoom, la netteté. Si son propre menu
   redresse les images tout seul, coupe cette fonction : elle se battrait avec la tienne.
2. Fais en sorte que l'image **déborde un peu** de l'écran de tous les côtés. padloom2 ne peut que
   rapetisser l'image, jamais l'agrandir au-delà de ce que l'appareil éclaire.
3. Ouvre l'écran et mets-le en plein écran (**F**). Garde la touche **C** appuyée **deux secondes** : une
   mire apparaît, avec un panneau.
4. Glisse chaque coin de la mire à la souris jusqu'au coin de l'écran. Pas besoin de viser le rond : le
   coin le plus proche suit la souris.
5. Affine au clavier : **Tab** passe au coin suivant, les **flèches** le déplacent d'un point, **Maj +
   flèche** de dix.
6. **Voir l'image** (**M**) cache la mire et montre ce qui est projeté. Reviens à la mire par la même touche.
7. **Terminer** (**Entrée**). Plus rien du réglage ne se voit.

- **Remettre l'image droite** (**R**) annule tout. Un second appui reprend ton réglage, si tu as appuyé
  par erreur ; une fois le panneau fermé, c'est trop tard.
- Un coin qui ne bouge plus est arrivé à la limite : padloom2 refuse les coins croisés et une image
  écrasée.
- Le cercle de la mire doit avoir l'air rond, et ses carreaux carrés. Sinon l'image est étirée : un des
  coins n'est pas au bon endroit, ou l'écran de la salle n'a pas les proportions de l'image.
- Une vidéo en cours continue pendant le réglage. Le public, lui, voit la mire : le widget **Écran du
  public** le rappelle à la régie.
- Hors du réglage, la souris et les flèches n'ont aucun effet, et un appui bref sur **C** non plus.

**Où ce réglage est gardé.** Dans le navigateur de l'ordinateur qui projette, tout de suite, sans rien
enregistrer. Il est encore là si tu fermes la page, si tu redémarres l'ordinateur ou padloom2. Il ne
part pas avec le projet : il dépend de la salle, pas du spectacle. Donc :

- **deux ordinateurs qui projettent** ont chacun leur réglage ;
- **deux vidéoprojecteurs sur le même ordinateur** : ouvre le second avec `?2` à la fin de l'adresse,
  `/p/projection/ecran?2`. Il a alors son propre réglage. Sans cela, les deux fenêtres partagent le même ;
- garde **la même adresse et le même navigateur** d'une fois sur l'autre : `localhost` et
  `192.168.1.20` comptent pour deux adresses. Une fenêtre de navigation privée oublie tout, effacer
  les données du navigateur aussi, et Safari peut le faire seul après une semaine sans ouvrir la page.

Le réglage est à refaire dès que le vidéoprojecteur bouge. Une seule image, un seul écran : padloom2 ne
fait ni masque, ni raccord entre deux vidéoprojecteurs.

### Projeter

Derrière un pad, pose l'un de ces blocs :

| Bloc | Ce qu'il fait |
|---|---|
| **Projeter une image** | l'image choisie remplace ce qui est à l'écran, avec un fondu en secondes (`0` : d'un coup) |
| **Projeter une vidéo** | la vidéo joue une fois ; sa dernière image reste à l'écran |
| **Projeter une vidéo en boucle** | la vidéo recommence jusqu'à ce qu'un autre pad la remplace |
| **Projeter une vidéo, puis noir** | la vidéo joue une fois, puis l'écran passe au noir |
| **Projeter la caméra** | ce que filme la caméra branchée sur l'ordinateur qui projette ([à préparer avant](#projeter-la-caméra)) |
| **Noir à l'écran** | l'image, la vidéo ou la caméra laisse place au noir, avec un fondu. Un [surtitre](#les-surtitres) affiché reste |

- **Arrêter une vidéo**, c'est mettre autre chose à sa place : *Noir à l'écran*, une image, une autre
  vidéo. Son image et son son s'en vont ensemble, le temps du fondu.
- Retoucher le pad d'une vidéo la **relance du début**. Pour qu'un double appui ne la relance pas,
  place un bloc [Ignorer un double appui](#éviter-quun-double-appui-relance-tout) avant.
- L'image est chargée entièrement avant que le fondu commence, et la vidéo prête à jouer : pas de
  clignotement. Sur un réseau lent, l'écran garde ce qu'il montrait jusque-là.
- Un pad touché pendant un fondu part de ce qu'on voit à ce moment-là. Le dernier geste gagne.
- La suite du flow **n'attend pas** la fin du fondu, ni celle de la vidéo. Pour enchaîner, mets un
  **Delay** de la durée voulue.
- L'image ou la vidéo choisie n'existe plus ? L'écran ne change pas et le bloc sort par `error`.
- **Panic** passe l'écran au noir d'un coup, coupe le son de la vidéo, éteint la caméra et efface le
  surtitre.
- Ces blocs marchent aussi dans une séquence. Si plusieurs écrans sont ouverts, ils montrent tous la
  même chose ; deux vidéos y sont lancées ensemble, mais pas calées à l'image près.

### Le son d'une vidéo

Le son sort de **l'ordinateur qui projette**, pas de celui de la régie : c'est lui qu'il faut brancher
sur la sono. Il ne passe pas par les groupes audio de padloom2, donc ni les faders de volume ni les
effets n'agissent dessus. Pour un son important, une autre solution : projeter une vidéo sans son et
lancer la musique avec un bloc audio, derrière le même pad.

Un navigateur **refuse de jouer du son tant que personne n'a cliqué dans la page**. Clique donc une
fois dans l'écran après l'avoir ouvert **ou rechargé** (la touche F compte aussi). Si tu oublies, la
vidéo joue quand même, muette ; le public ne voit aucun message, et un clic dans la page ramène le son.

Safari est plus strict et peut demander un clic à chaque vidéo : préfère Chrome, ou autorise la
lecture automatique pour cette adresse dans *Réglages → Sites web* de Safari.

### Projeter la caméra

Un visage en gros plan, des mains sur une table, une marionnette : une caméra montre au fond de la salle
ce qu'on n'y voit pas. Elle se branche en USB sur **l'ordinateur qui projette**, celui où la page de
l'écran est ouverte ; pas sur la régie, si ce sont deux ordinateurs.

**La limite à connaître.** Un navigateur n'ouvre une caméra que dans une page en `localhost` ou en
**HTTPS**. Donc :

- vidéoprojecteur sur l'**ordinateur de régie** : ouvre l'écran avec une adresse qui commence par
  `http://localhost`. C'est le cas le plus simple ;
- écran sur un **second ordinateur**, avec une adresse comme `http://192.168.1.20:8000` : la caméra y est
  impossible. Il faut servir padloom2 en HTTPS (voir deploy.md), ou projeter depuis la régie.

**La préparer, avant l'arrivée du public.** Le navigateur demande l'autorisation la première fois, et sa
question s'affiche à l'écran.

1. Dans l'écran, garde **C** appuyée deux secondes, puis clique **Préparer la caméra**.
2. Autorise-la quand le navigateur le demande, pour toutes les visites et pas seulement cette fois. Son
   image apparaît dans le panneau.
3. S'il y a plusieurs caméras, clique celle que tu veux. padloom2 retient la première ouverte, ou celle
   que tu as choisie, au même endroit que [le réglage de l'image](#redresser-limage).
4. **Terminer**, puis essaie ton pad.

**Pendant le spectacle**, le bloc *Projeter la caméra* la met à l'écran avec un fondu, et n'importe quelle
autre projection la remplace.

- Le voyant de la caméra s'allume quand elle arrive à l'écran et s'éteint quand elle n'y est plus.
  L'allumage prend une seconde ou deux : l'écran garde ce qu'il montrait en attendant.
- **Jamais son micro** : padloom2 ne le demande pas.
- L'image a un léger retard, comme toute caméra branchée sur un ordinateur. Sur un comédien qu'on voit
  aussi en vrai, il se remarque.
- L'image n'est pas retournée comme dans un miroir.
- Tant que la caméra n'a pas été autorisée, le pad ne fait rien, plutôt que d'afficher la question du
  navigateur devant le public.
- La caméra choisie manque ? padloom2 n'en prend **jamais une autre** à sa place : le public verrait peut-être
  la régie. Pour en changer, repasse par le panneau.
- **Débranchée pendant qu'elle est à l'écran**, sa dernière image y reste. Rebranchée, elle revient seule en
  quelques secondes.
- Une seule caméra par écran : deux pads ne peuvent pas passer de l'une à l'autre.
- Firefox et Safari peuvent redemander l'autorisation à chaque ouverture de la page : préfère Chrome ou
  Edge, ou refais l'étape 1 après chaque rechargement.

### Les surtitres

Un **surtitre** est un texte court projeté pendant qu'on joue : la traduction d'une réplique, les paroles
d'un chant. On les prépare à l'avance dans une **liste**, puis on les fait défiler un par un.

**Écrire la liste.** *Déclarer → Surtitres → + Ajouter*. Donne-lui un nom, puis tape ou colle le texte :

```
Où étais-tu ?

Au théâtre.
Je t'ai attendu.

-

Il fait nuit.
```

- **Une ligne vide** sépare deux surtitres. Plusieurs lignes vides comptent pour une : un texte collé
  depuis un traitement de texte passe sans nettoyage.
- **Un simple retour à la ligne** reste dans le même surtitre, ici le deuxième, sur deux lignes.
- **Un tiret seul** (`-`) fait un **surtitre vide** : rien à l'écran pendant un silence, sans que la
  personne en régie change de geste. Elle appuie sur *suivant*, comme pour les autres.
- Le texte s'affiche tel que tu l'as écrit : accents, guillemets, autres alphabets.

À droite s'affiche ce que donne ton texte, avec les **numéros**. Clique un surtitre pour le voir dans
l'aperçu, et règle sa **taille** et sa **position**, de tout en haut à tout en bas. Ces deux réglages
valent pour toute la liste. La taille est une part de la hauteur de l'écran : elle reste juste quel que
soit le vidéoprojecteur. Un texte trop long passe à la ligne, puis rétrécit s'il ne tient toujours pas.
Un bandeau sombre derrière les lettres les garde lisibles sur une image claire.

Un projet peut avoir plusieurs listes, une par acte ou par chant. Elles font partie du projet : elles
partent avec son export et reviennent à l'import.

**Les pads.** Un geste par bloc :

| Bloc | Ce qu'il fait |
|---|---|
| **Surtitre suivant** | montre le suivant. Après le dernier, plus rien à l'écran |
| **Surtitre précédent** | revient au précédent. Avant le premier, plus rien à l'écran |
| **Aller au surtitre n°** | montre ce numéro. `0` revient au début sans rien montrer |
| **Effacer le surtitre** | plus rien à l'écran, mais la place est gardée : *suivant* donne celui d'après, *précédent* remet celui que tu viens d'effacer |

- Pour tout conduire d'une main, pose un widget [Clavier](#jouer-les-pads-au-clavier) dans la vue et associe
  *suivant* et *précédent* à deux touches, ou à une télécommande de présentation.
- Chaque liste garde sa place. Une seule est à l'écran à la fois : lancer un chant remplace le surtitre
  de l'acte, et l'acte reprend ensuite où il en était.
- **Avant chaque représentation**, lance *Aller au surtitre n°* avec `0` : la place de la veille est
  encore là si padloom2 n'a pas été arrêté.
- Un numéro qui n'existe pas, une liste vide ou supprimée : l'écran ne change pas et le bloc sort par
  `error`. Si tu supprimes la liste **affichée**, son surtitre s'efface.

**Par-dessus l'image.** Les surtitres et l'image sont indépendants. Changer d'image ou de vidéo n'efface
pas le surtitre, et **Noir à l'écran** non plus : le texte continue sur fond noir. Pour que tout
disparaisse, mets *Noir à l'écran* et *Effacer le surtitre* derrière le même pad. **Panic** fait les deux.

**En régie**, le widget **Surtitres** montre ce que le public lit et ce que donnera le prochain *suivant*,
avec la place (`37 / 104`). Il suit la dernière liste lancée. Avant le premier appui, il montre celle du
projet s'il n'y en a qu'une.

**Corriger pendant la représentation.** *Modifier*, corrige, *Enregistrer* : si le surtitre est à
l'écran, le nouveau texte y arrive en deux secondes environ. La place ne bouge pas, même si tu ajoutes ou
retires des surtitres avant lui : padloom2 suit le texte, pas le numéro. Un pad *Aller au surtitre n°*,
lui, garde son numéro ; vérifie-le après un ajout.

### Savoir ce que fait l'écran

L'écran n'affiche jamais de message, puisque le public le regarde. C'est la régie qui est prévenue, à
deux endroits : le widget **Écran du public**, à poser dans ta vue, et *Déclarer → Projection*.

| Ce qu'il dit | Ce que ça veut dire |
|---|---|
| le nom du fichier, *Caméra* ou *Noir* | c'est ce qui est demandé à l'écran |
| *Rien demandé* | aucun pad n'a rien projeté depuis le démarrage de padloom2 |
| *chargement…* | la vidéo arrive, ou le réseau est trop lent pour elle. Si ça dure, la page est peut-être cachée derrière une autre fenêtre |
| *terminée* | la vidéo est arrivée au bout |
| *Aucun écran ouvert* | la page de l'écran est fermée, ou son ordinateur n'est plus sur le réseau |
| *Son coupé* | personne n'a encore cliqué dans la page de l'écran |
| *Fichier illisible* | le navigateur de l'écran n'arrive pas à ouvrir ce fichier. L'écran garde ce qu'il montrait. Convertis la vidéo en MP4 (H.264) |
| *Réglage en cours* | le panneau de réglage est ouvert dans la page de l'écran, et le public le voit |
| *Caméra impossible* | l'écran n'est ouvert ni en `localhost` ni en HTTPS |
| *Caméra pas autorisée* | personne ne l'a encore préparée dans cette page |
| *Caméra refusée* | l'autorisation a été refusée. Clique sur l'icône à gauche de l'adresse du navigateur pour la rendre. Sur un Mac, regarde aussi *Réglages Système → Confidentialité et sécurité → Caméra* ; sous Windows, *Paramètres → Confidentialité → Caméra* |
| *Caméra absente ou débranchée* | la caméra choisie n'est pas là. L'écran garde ce qu'il montrait |
| *La caméra ne répond pas* | souvent prise par un autre logiciel (visioconférence) : ferme-le |

### Emporter un projet qui a des vidéos

L'export emporte les vidéos que les blocs du projet utilisent. Le fichier peut donc être très lourd,
et sa préparation prendre plusieurs minutes.

**L'import, lui, s'arrête à 2000 Mo** pour tout le contenu du projet : vidéos, images et sons compris.
Au-delà, il répond « Archive trop volumineuse » et ne crée rien. L'export ne t'en avertit pas : regarde
la taille du fichier. Trois solutions :

- réduire les vidéos : en 1920 × 1080, 8 Mbit/s suffisent, soit environ 60 Mo par minute ;
- ou emporter les vidéos à part. Garde une copie des fichiers, supprime les plus lourds dans
  *Déclarer → Projection*, puis exporte : l'export signale qu'ils manquent. Sur l'autre ordinateur,
  importe le projet, puis les vidéos dans *Déclarer → Projection*. Si elles y portent **le même nom**
  qu'avant, les blocs les retrouvent ;
- ou, si tu lances padloom2 depuis un terminal sur l'autre ordinateur, relever la limite avec la
  variable `MAX_IMPORT_MB`. Chaque fichier passe alors en entier dans la mémoire de l'ordinateur.

### Si la liaison se coupe

L'écran garde l'image et se reconnecte seul. Rechargé, ou rallumé, il retrouve ce qui doit être à
l'écran. Une vidéo continue tant qu'elle a de l'avance ; si elle finit par s'arrêter, elle repart en
quelques secondes une fois la liaison revenue, là où elle devrait en être. Page rechargée : elle reprend
aussi à peu près où elle en était, mais sans son jusqu'à ce que tu cliques dans la page. Si c'est **padloom2** qui redémarre, l'écran garde aussi son image, mais padloom2 a oublié
laquelle : recharger la page à ce moment-là donne le noir, jusqu'au prochain pad.

La **caméra** ne passe pas par padloom2 : une coupure du réseau ne l'arrête pas. Le [réglage de
l'image](#redresser-limage) non plus n'en dépend pas.

Le **surtitre** revient aussi après un rechargement. Si padloom2 redémarre pendant que l'écran est ouvert,
l'écran lui rend la place : le suivant est bien le suivant. Si l'écran a été fermé entre-temps, la place
est perdue : reprends avec *Aller au surtitre n°*.

---

## 13. Les séquences

Pack `sequences`. *Déclarer → Séquences.*

Une séquence place des blocs sur une **timeline** : « ce son, avec ces lumières qui montent à
12 s, ce noir à 40 s », sans câbler des attentes à la main. Un pad la lance avec le bloc **Lancer
séquence**.

### Construire

- **Créer** : « Créer » sur la page, puis l'éditeur s'ouvre. Chaque piste est une ligne ; **+
  Piste** en ajoute.
- **Ajouter un bloc** : choisis son type dans la liste, puis **double-clique** sur une piste à
  l'instant voulu. C'est un vrai bloc de la bibliothèque, avec les mêmes réglages que sur un pad.
- **Déplacer, allonger** : glisse le bloc pour changer son départ (par pas de 0,05 s), tire la
  poignée de droite pour sa durée. Les mêmes valeurs se tapent dans le panneau. Un bloc de durée 0
  est un repère instantané.
- **Changer de piste** : glisse le bloc vers le haut ou le bas.
- **Aimantation** : un bloc s'accroche au début ou à la fin des autres quand il en approche.
  **Alt** maintenu la désactive.
- **Après un autre bloc** : règle « Départ » sur *Après un autre bloc* et le bloc démarre à la fin
  d'un autre, avec un décalage éventuel. Si tu déplaces ou allonges le premier, le second suit. Sa
  bordure est en pointillés.
- **Les fondus** : pour les blocs DMX, le rappel de mémoire et le volume, le fondu dure **par
  défaut toute la durée du bloc** — un bloc de 4 s donne un fondu de 4 s. « Durée personnalisée »
  permet autre chose. **Rappeler une mémoire (montée et descente)** garde ses deux temps, et c'est la durée du
  bloc qui se règle sur le plus long. En la raccourcissant à la main, une pause après la fin du bloc laisserait
  la lumière à mi-chemin.
- **Lecture audio** : choisir un fichier règle la durée du bloc sur celle du son, et affiche sa
  forme d'onde.
- **Lecture en fondu**, **Fondu enchaîné** et **Lecture d'un extrait** : ils marchent, mais mettre la
  séquence en pause les arrête au lieu de les figer. À la reprise, ou si tu sautes au milieu du bloc, le
  son repart de sa position de départ. Pour un son qui doit tenir une pause, prends *Lecture audio*.

### Jouer

**▶** lance depuis le curseur (clique sur la règle pour le placer), **■** arrête tout ce que la
séquence a lancé, **❚❚** fige et **▶ Reprendre** repart du même point. Coche **Boucle** pour
relancer à la fin. Pendant la lecture, clique sur la règle pour sauter ailleurs.

Pendant la lecture, la timeline défile toute seule pour garder la tête de lecture (le trait rouge)
à l'écran : quand elle arrive au bord droit, la vue avance d'une page. Si tu fais défiler la
timeline toi-même pendant la lecture, elle arrête de suivre et te laisse regarder ailleurs ; elle
reprend au prochain **▶**, **▶ Reprendre** ou **● Enregistrer**.

En pause, les sons sont figés **par groupe de lecture**, et un fondu en cours reprend avec le
temps qu'il lui restait.

> **Une séquence part de l'état courant.** Ses blocs ne changent que ce qu'ils touchent : si un
> projecteur est déjà allumé quand tu la lances, il le reste jusqu'au premier bloc qui l'éteint.
> Pour un départ toujours identique, mets un bloc de noir instantané à 0 s. **■** n'éteint rien
> non plus — seul le Panic met le noir.

### Enregistrer en jouant

Tu peux jouer la lumière en suivant la musique et laisser la séquence noter tes gestes.

1. Pose la musique (un bloc **Lecture audio**) et place le curseur sur la règle.
2. Clique **● Enregistrer** : la lecture part du curseur, et « ● Enregistrement » clignote en haut.
3. Touche tes pads — à la souris dans une vue, au contrôleur MIDI, en OSC. Chaque appui pose un
   bloc **Déclencher un widget** à l'instant où il a eu lieu, sur une piste neuve *Enregistrement
   1*. Le bloc porte le nom du pad.
4. **■** arrête et garde ce qui a été posé.

Pendant la prise, la timeline suit la tête de lecture comme pendant **▶** : tu vois chaque bloc se
poser, même au bout d'une minute de musique.

Ensuite, c'est une piste comme les autres : glisse les blocs pour les recaler, efface ceux de
trop. **▶** rejoue tes appuis, donc la même lumière. **⌘Z** juste après retire toute la prise
d'un coup.

| | |
|---|---|
| Une deuxième prise | va sur une nouvelle piste, *Enregistrement 2* ; la première reste |
| En pause | les appuis ne sont pas notés |
| Un pad d'un autre projet | ignoré |
| Une prise sans appui | ne crée pas de piste |
| Un fader | s'enregistre aussi, en quelques blocs (voir ci-dessous) |
| Un pad déclenché en OSC ou au MIDI | reste un appui, même si le message porte une valeur |
| Les prises précédentes | jouent pendant la nouvelle (les faders bougent à l'écran), mais ne s'y notent pas une seconde fois |

**Les faders.** Un fader bougé pendant la prise, à l'écran, au MIDI ou en OSC, pose lui aussi des
blocs **Déclencher un widget**, chacun avec la valeur du fader à cet instant (« Face J — 42 % »).
Un fader envoie des dizaines de valeurs par seconde ; la prise n'en garde que quelques-unes :

| Un bloc est posé… | |
|---|---|
| au départ du geste | la première valeur reçue — sauf si le fader y était déjà au bloc d'avant |
| tous les dixièmes de course | dès que le fader s'est éloigné de 10 % du dernier bloc ; le bloc est daté du moment où tu passais à mi-chemin |
| à chaque changement de sens | la valeur où tu as fait demi-tour |
| à l'arrêt | la dernière valeur, quand le fader ne bouge plus depuis un quart de seconde |

Monter un fader de 0 à 100 % en 2 secondes pose une douzaine de blocs. Au **▶**, chaque bloc remet
le fader à sa valeur d'un coup, et le fader bouge à l'écran avec lui. La lumière suit le mouvement
par petits paliers : chaque palier arrive un peu en avance sur ton geste, puis un peu en retard,
jamais à plus d'environ 5 % de ce que tu avais joué. Elle finit exactement au même niveau.

> Les blocs posés pendant la prise ne se déclenchent pas pendant cette même prise : la séquence
> joue la version qu'elle avait au moment où tu as cliqué **●**. Ils jouent dès le prochain **▶**.

### De la répétition au spectacle

Le parcours complet, pour un spectacle en trois morceaux dont tu joues la lumière à la main.

**1. Une séquence par morceau.** *Déclarer → Séquences*, « Créer » : *Acte 1*, *Acte 2*,
*Acte 3*. Une séquence se lance en entier, toutes pistes comprises : un morceau par séquence,
c'est ce qui permet de lancer chacun seul le soir venu.

**2. La musique.** Dans chaque séquence, un bloc **Lecture audio** à 0 s, avec le fichier du
morceau.

**3. Les pads que tu vas jouer.** Une vue de jeu (par exemple *Pads*) avec un pad par état
lumineux : *Entrée public*, *La place en fête*, *Noir final*… Chaque pad rappelle une mémoire,
avec le fondu qui lui va. C'est la lumière que tu veux ; la séquence ne notera que **quand** tu
l'appelles.

**4. La prise.** Ouvre la séquence, curseur à 0, **● Enregistrer**, et joue les pads sur la
musique, comme en répétition. **■** à la fin. Recommence autant que tu veux : chaque prise a sa
piste.

**5. Le recalage.** Glisse les blocs qui sont partis trop tôt ou trop tard, efface ceux de trop.
Pour comparer deux prises, rends l'une muette (**M** sur sa piste) et écoute l'autre avec **▶**.
Garde la meilleure, supprime les autres.

**6. La vue de spectacle.** Une vue à part (par exemple *Spectacle*) avec :

| Widget | Ses blocs |
|---|---|
| un **Pad de séquence** par acte, réglé sur la séquence de l'acte | **Arrêter toutes les séquences**, puis **Lancer séquence** pour la même séquence |
| un pad *Stop* | **Arrêter toutes les séquences** |
| un **Moniteur de séquence** | rien : laisse « Séquence » vide, il montre celle qui joue |

Fais le premier pad d'acte, puis copie-le (**⌘C**, **⌘V**, cf. *Copier et coller un widget*) : il ne
reste qu'à changer son libellé, et sa séquence à deux endroits — le réglage « Séquence » du pad
et le bloc **Lancer séquence**.

Le pad de l'acte qui joue s'allume (vert par défaut, « Couleur en lecture » pour changer) et une
barre en bas montre où en est l'acte. Il redevient normal tout seul à la fin de la séquence, au
*Stop*, au **Panic**, ou quand un autre acte démarre. Si tu recharges le Player pendant un acte,
le pad se rallume aussitôt. Seul l'écran s'allume : le bouton du contrôleur
physique, lui, ne suit pas.

**7. Le soir du spectacle.** Ouvre la vue *Spectacle* dans le Player. Un appui sur *Acte 1*
lance la musique et rejoue tes appuis aux instants enregistrés ; le moniteur montre la tête de
lecture qui avance sur la prise. Entre deux actes, rien ne bouge : la lumière reste celle du
dernier appui jusqu'au pad suivant.

| | |
|---|---|
| Lancer un acte n'arrête pas les autres | d'où le **Arrêter toutes les séquences** en tête de chaque pad d'acte. Sans lui, l'acte précédent continue de rejouer ses appuis par-dessus le nouveau |
| La vue de jeu n'a pas besoin d'être ouverte | la séquence rejoue les pads eux-mêmes, où qu'ils soient |
| Tu modifies un pad de jeu après la prise | la séquence rejoue le pad tel qu'il est **maintenant** : changer sa mémoire change la lumière de toutes les prises qui l'appellent |
| Tu supprimes un pad de jeu | ses appuis enregistrés ne font plus rien ; le reste de la séquence joue normalement |
| Un acte de plus | une séquence, et une copie d'un pad d'acte dont tu changes la séquence (réglage du pad et bloc). Rien à retoucher ailleurs |
| Le pad d'acte ne s'allume pas | son réglage « Séquence » n'est pas la séquence que lance son bloc |

### Raccourcis

| | |
|---|---|
| **Espace** | lire / pause / reprendre |
| **Échap** | arrêter |
| **Suppr** | effacer la sélection |
| **⌘A** | tout sélectionner |
| **⌘Z** / **⇧⌘Z** | annuler / rétablir |
| **⌘C**, **⌘V**, **⌘D** | copier, coller à la tête de lecture, dupliquer juste après |
| **Maj/⌘ + clic** | ajouter ou retirer un bloc de la sélection |
| **M** sur une piste | la rendre muette |

Glisser sur le fond d'une piste trace un lasso. Glisser un bloc sélectionné déplace tout le
groupe. Le panneau de droite reste vide tant que plusieurs blocs sont sélectionnés.

Les modifications s'enregistrent toutes seules. Une séquence **déjà en cours** garde l'ancienne
version jusqu'au prochain lancement, et le Panic arrête toutes les séquences.

---

## 14. Les macros

*Construire → Macros.* Une macro est un script gardé sous un nom, qu'on relance d'un clic.

Elle sert à **poser des vues et des widgets à ta place**. Quand une vue reproduit la disposition
d'un contrôleur — 64 pads, 9 faders, chacun avec ce qu'il déclenche et son bouton physique —,
l'écrire prend dix minutes contre une soirée de clics. Et surtout, tu peux la relancer après avoir
changé d'avis sur une couleur.

**+ Ajouter** ouvre l'éditeur avec un exemple qui marche. Tu donnes un nom, tu écris le code, et
**▶ Exécuter** l'enregistre puis la lance. Le résultat s'affiche en dessous : ce que le script a
affiché, ou l'erreur **avec son numéro de ligne**.

Trois choses à savoir :

- **Une macro qui échoue s'arrête en chemin, et ce qu'elle a déjà posé reste.** Corrige et
  relance, plutôt que de nettoyer à la main.
- **Une macro peut écraser une vue existante du même nom**, avec tout ce que tu avais réglé
  dessus. C'est ce qui la rend rejouable ; c'est aussi ce qui fait perdre les retouches manuelles.
- **Une vue déjà ouverte se met à jour toute seule.** Un Player reprend la nouvelle disposition ;
  si tu étais en train de l'éditer, l'éditeur te propose un bouton « Recharger » au lieu d'écraser
  ton travail.

Les verbes disponibles sont ceux de `pl`, et l'autocomplétion les propose. La référence complète,
avec des exemples, est dans [pl.md](pl.md).

---

## 15. Quand ça ne marche pas

| Ce que tu observes | À regarder en premier |
|---|---|
| un bouton ne fait rien | ouvre sa page de blocs, clic droit → **Déclencher** : si ça marche là, le problème est le déclencheur, pas le flow |
| un bouton physique ne répond pas | la liaison est propre à la vue : vérifie que c'est bien **cette** vue qui est ouverte dans le Player |
| une touche du clavier ne lance rien | la fenêtre du Player est-elle active ? Clique dedans. La touche doit être dans un widget Clavier de **cette** vue |
| un pad ne répond qu'une fois sur deux | y a-t-il un bloc **Ignorer un double appui** dans son flow ? Sa durée est peut-être trop longue |
| un pad affiche « Relâché trop tôt », « Annulé » ou « Un seul doigt » | c'est un [Pad (appui long)](#protéger-un-pad-dun-appui-involontaire) : garde un seul doigt dessus, sans bouger, jusqu'à la fin du décompte |
| un fader physique ne commande plus rien | y a-t-il un trait jaune sur le fader à l'écran ? Un bloc [Reprise douce](#éviter-quun-fader-fasse-sauter-la-lumière) attend qu'il rejoigne la valeur en place : va dans le sens indiqué |
| un pad ne change rien sur le vidéoprojecteur | le fichier existe-t-il encore dans *Déclarer → Projection* ? La page ouverte est-elle bien `/p/projection/ecran`, sur le bon serveur ? Le widget [Écran du public](#savoir-ce-que-fait-lécran) dit s'il est illisible |
| *Surtitre suivant* ne montre rien | regarde le widget **Surtitres** : la liste est peut-être à sa fin (la place de la veille), ou le surtitre est un tiret seul, donc vide |
| l'image projetée est de travers | [redresse-la](#redresser-limage) : touche **C** tenue deux secondes dans la page de l'écran |
| la caméra n'arrive pas sur le vidéoprojecteur | le widget [Écran du public](#savoir-ce-que-fait-lécran) dit pourquoi. Le plus souvent : page ouverte ni en `localhost` ni en HTTPS, ou caméra [pas préparée](#projeter-la-caméra) |
| une vidéo projetée n'a pas de son | clique une fois dans la page de l'écran. Le son sort de l'ordinateur qui projette, pas de la régie |
| un spectacle qui marchait hier a des trous aujourd'hui | la page [Vérifier avant le spectacle](#vérifier-avant-le-spectacle) liste les fichiers, les objets et les appareils qui manquent |
| rien ne sort côté lumière ou son | le périphérique est-il le bon dans le bloc ? Le général (grand master) n'est-il pas à zéro ? La [table lumière](#essayer-un-canal--la-table-lumière) montre ce qui est envoyé, canal par canal |
| padloom2 a redémarré, et la lumière s'éteint au premier pad | [remets la lumière d'avant](#retrouver-la-lumière-après-un-redémarrage), dans *Déclarer → Table lumière* |
| un pad s'allume tout seul, ou au mauvais endroit | deux onglets Player ouverts sur la même vue — n'en garde qu'un |
| une couleur n'apparaît pas sur le contrôleur | elle est probablement trop sombre : sous un quart de luminosité, la LED s'éteint |
| un changement visuel n'apparaît pas après une mise à jour | le Player affiche une version compilée : il faut reconstruire le frontend et relancer le service |
| une brique décrite ici n'existe pas chez toi | son pack n'est pas installé, ou il est masqué pour ce projet (page *Projets* → **Packs**) |
| un widget **Signal** affiche « Aucun téléphone » | l'écran du téléphone s'est peut-être éteint : [coupe sa mise en veille](#prévenir-les-coulisses-sans-parler). Le poste choisi sur le téléphone porte-t-il le même nom, dans le même projet ? |
| « Spectacle verrouillé » s'affiche en rouge | quelqu'un a mis le [verrou](#verrouiller-le-spectacle) : *Déclarer → Verrou de spectacle*, bouton gardé appuyé deux secondes |
| une vue ou un projet a disparu, ou a été abîmé | les [versions](#les-versions) de la vue, puis les [sauvegardes automatiques](#revenir-à-une-sauvegarde) |
| une séquence ne repart pas au même état | elle part de l'état courant : mets un bloc de remise à zéro à 0 s |

Ce qui **ne survit pas** au redémarrage du serveur : les compteurs de GO, les états
allumé/éteint, le mode aveugle, les niveaux de submaster, les effets en cours, la lumière d'avant de la table lumière, l'image, la vidéo ou la caméra projetée, les signaux et les messages des coulisses. Ce
qui survit :
tout ce qui est enregistré — les vues, les blocs, les mémoires, les projecteurs. La lumière en place, elle, est
notée, et [se remet d'un bouton](#retrouver-la-lumière-après-un-redémarrage).

---

## 16. Recettes

Des montages courants. Ceux qui parlent de lumière ou de son supposent le pack installé.

**Un pad qui enchaîne les cues.** Un bloc **Étape suivante (GO)** (liste « go », 4 étapes) ;
branche la sortie `1` sur un « Rappeler une mémoire », la `2` sur la suivante, etc. Chaque appui
avance. Un second pad avec **Remettre à zéro une liste d'étapes** (même nom de liste) remet le
compteur à 1.

**Un pad qui bascule allumé/éteint.** Un bloc **Basculer état**, puis un **Couleur du widget** sur
chacune de ses deux sorties.

**Un fader de mémoire.** Sur un fader, un bloc **Submaster (niveau d'une scène)** réglé sur la
mémoire voulue, niveau = « Fader ». Un fader par mémoire ; ils se mélangent.

**Une respiration ou un chenillard.** Un pad avec **Effet sur des projecteurs**, un second pad
avec **Arrêter l'effet** portant le même nom.

**Préparer un état sans l'envoyer.** Un pad **Entrer en mode aveugle**, tu règles tes faders ou tu
rappelles une mémoire, tu **enregistres**, puis un pad **Aveugle : appliquer et sortir** ou
**Aveugle : annuler et sortir**.

**Repérer un projecteur.** Sélectionne-le, puis un pad **Highlight — Allumer** ; un second pad
**Rendre la lumière d'avant**.

**Voir quels projecteurs sont sélectionnés.** Derrière chaque pad de sélection, un bloc **Éclairer
les pads de sélection** : les sélectionnés restent vifs, les autres passent en veilleuse.

**Suivre une séquence dans le Player.** Pose un widget **Moniteur de séquence** dans la vue.

**Tout couper.** Un pad **Panic** bien en vue, à portée de main.
