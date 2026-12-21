# Pack `sequences` — Timeline

Une séquence place des blocs dans le temps et les exécute à l'instant dit. C'est une `Entity` de `kind` « sequence », mais le pack garde son routeur et son éditeur : une timeline n'est pas un formulaire, la page générique d'entités ne saurait pas la rendre.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | `play_sequence`, `pause_sequence`, `resume_sequence`, `stop_sequence`, `stop_all_sequences` |
| Widgets | `seqmonitor`, `seqpad` |
| Pages | `/p/sequences`, `/p/sequence-editor` |
| Types d'entité | `sequence` |
| État live | `live.pack.sequences` (`live.ts`) |
| Façade `pl` | `pl.sequence` |

Tout est dans `packs/sequences/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**● Enregistrer**, dans l'éditeur, lit la séquence et pose un bloc `trigger_widget` (*Déclencher
un widget*, pack `base`) à chaque pad du projet touché, à l'instant de la tête de lecture, sur une
piste *Enregistrement N* neuve par prise. Un fader bougé (écran, MIDI, OSC) pose aussi des blocs
`trigger_widget`, avec sa valeur `v` : quelques-uns par geste (départ, tous les 10 % de course,
changements de sens, arrêt), pas un par valeur reçue. Un fader, c'est un widget continu (fader,
potentiomètre) : un pad reste un appui, même déclenché par un message qui porte une valeur. Au
rejeu, le fader bouge à l'écran, et une prise en cours ne reprend pas ce que la séquence rejoue.
Sans le pack `base`, le bouton est grisé.

Une séquence qui a lancé un effet ou une lecture audio les coupe elle-même à l'arrêt, au
déplacement ou à la mise en pause — sans connaître ces deux packs : elle l'annonce, eux
réagissent s'ils sont présents. Retirer `packs/dmx/` ou `packs/audio/` laisse ce pack
fonctionner normalement pour tout le reste ; seuls ces deux gestes-là n'ont alors plus personne
à qui parler.

Le **Pad de séquence** (`seqpad`) est un pad dont le flow tourne à l'appui, comme celui de
`base`, et qui s'allume tant que la séquence choisie dans son réglage joue, avec sa progression.
Fin, arrêt, Panic : il s'éteint seul, sans bloc de couleur. Il n'allume pas la LED d'un contrôleur.

**Supprimer `packs/sequences/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
