# Pack `projection` — Projection

Des images, des vidéos, une caméra et des surtitres sur un vidéoprojecteur, lancés par les pads d'une vue.
L'écran du public est une page à part, qui ne montre que ce que les blocs lui demandent. L'usage, pas à pas :
[guide, §12](../user-guide.md#12-lécran-de-projection).

## Ce qu'il apporte

| | |
|---|---|
| Blocs (10) | `project_image` (Projeter une image), `project_video` (Projeter une vidéo), `project_video_loop` (Projeter une vidéo en boucle), `project_video_black` (Projeter une vidéo, puis noir), `project_camera` (Projeter la caméra), `project_black` (Noir à l'écran), `surtitle_next` (Surtitre suivant), `surtitle_previous` (Surtitre précédent), `surtitle_goto` (Aller au surtitre n°), `surtitle_clear` (Effacer le surtitre) |
| Widgets (2) | `ecran_public` (Écran du public), `surtitres` (Surtitres : celui en cours et le suivant) |
| Pages | `/p/projection` (importer et supprimer les images et les vidéos, état de l'écran, au menu *Déclarer*) · `/p/projection/ecran` (l'écran du public, sans entrée de menu) · `/p/surtitres` (écrire les listes de surtitres, au menu *Déclarer*) |
| Types d'entité | `files` (virtuel : les images et les vidéos importées, listable, pas éditable ; l'attribut `media` vaut `image` ou `video`) · `surtitres` (une liste de surtitres du projet : `texte`, `taille`, `hauteur`) |
| Routes | `/api/projection/images`, `/api/projection/videos`, `/api/projection/ecrans`, `/api/projection/surtitres/decoupe`, WebSocket `/ws/projection` et `/ws/projection/surtitres` — [api.md](../api.md#projection) |

**Ce qui est à l'écran** est retenu par padloom2, pas par la page : un écran rechargé ou rebranché le
retrouve. Tous les écrans ouverts montrent la même chose. Un redémarrage de padloom2 l'oublie ; les
écrans restés ouverts gardent leur image, et leur vidéo continue.

**Une vidéo** part de son début à chaque appui. Une page rechargée la reprend à peu près où elle en est.
Son son suit le fondu, et sort de l'ordinateur qui projette. Si le navigateur refuse le son parce que
personne n'a cliqué dans la page, la vidéo joue muette. Si elle ne peut pas être lue, l'écran garde ce
qu'il montrait. Dans les deux cas, le widget **Écran du public** et la page *Projection* le disent ;
l'écran, jamais.

**Les surtitres** sont une couche à part, par-dessus l'image : changer d'image ou passer au noir ne les
efface pas. Un surtitre par paragraphe ; un tiret seul en fait un vide. Chaque liste garde sa place, y
compris quand on corrige le texte ou qu'on ajoute des surtitres avant celui qui est affiché. Une correction
arrive à l'écran en deux secondes environ. Après un redémarrage de padloom2, un écran resté ouvert lui
rend la place ; sans lui, elle est perdue. Les listes voyagent avec le projet, la place non.

**La caméra** est celle de l'ordinateur où la page de l'écran est ouverte, sans son. Deux écrans sur deux
ordinateurs montrent donc chacun la leur. Elle n'est allumée que pendant qu'elle est à l'écran. Un
navigateur ne l'ouvre qu'en `localhost` ou en HTTPS, et après une autorisation donnée une fois dans la
page. Refusée, absente, débranchée ou prise par un autre logiciel : l'écran garde ce qu'il montrait, et le
widget **Écran du public** dit pourquoi.

**Le réglage de l'écran** s'ouvre dans la page elle-même, touche C tenue deux secondes : les quatre coins de
l'image, sur une mire, et le choix de la caméra. Il redresse toutes les couches ensemble, surtitre compris.
Il est gardé par le navigateur de l'ordinateur qui projette, pour cette adresse : ni dans la base, ni dans
l'export, ni dans les sauvegardes. `/p/projection/ecran?2` a son propre réglage, pour un second
vidéoprojecteur sur le même ordinateur.

**Panic** passe l'écran au noir, sans fondu, coupe le son de la vidéo, éteint la caméra et efface le surtitre.

**Les images** sont vérifiées d'après leur contenu, pas d'après leur nom : JPEG, PNG, WebP ou GIF,
30 Mo au plus. Un SVG, qui peut contenir un programme, est refusé.

**Les vidéos** aussi : MP4, WebM ou MOV, 2000 Mo au plus. Un fichier au bon format peut quand même
contenir une image que le navigateur ne connaît pas (HEVC, ProRes) : la page d'import l'essaie et
prévient. Une vidéo est écrite sur le disque à mesure qu'elle arrive, et lue par morceaux : sa taille
ne pèse pas sur la mémoire. Un import interrompu ne laisse rien.

**Où elles sont** : dans un dossier `projection`, à l'intérieur du dossier des sons (`audio` dans le
dossier de données, ou `AUDIO_FILES_DIR`). C'est ce qui leur permet de partir avec l'export d'un
projet et de revenir à l'import. Seuls partent les fichiers qu'un bloc du projet utilise ; l'import
refuse un projet de plus de 2000 Mo
([que faire](../user-guide.md#emporter-un-projet-qui-a-des-vidéos)). Ce dossier ne
se renomme pas et ne se déplace pas depuis padloom2 ; ne le fais pas non plus à la main, les blocs ne
retrouveraient plus leurs fichiers. Sans le pack `audio`, elles vont dans
un dossier `files` du dossier de données.

**Avant de supprimer** une image ou une vidéo, la page dit combien de blocs la projettent et où, dans tous les
projets, les séquences, les modèles de vue et les versions gardées, et quels scripts écrivent son nom.

Les [sauvegardes automatiques](sauvegarde.md) ne les contiennent pas.

**Supprimer `packs/projection/`** retire les trois pages, les dix blocs et les deux widgets. Les images
et les vidéos restent sur le disque, les listes de surtitres dans la base,
le réglage de l'écran dans le navigateur.
