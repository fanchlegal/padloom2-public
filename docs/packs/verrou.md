# Pack `verrou` — Verrou de spectacle

Pendant la représentation, empêche de modifier ou d'effacer par accident ce qui a été préparé. Tout ce
qui se joue continue de marcher.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Widgets | aucun |
| Page | *Déclarer → Verrou de spectacle* : verrouiller, déverrouiller |

**Verrouiller** se fait d'un clic. **Déverrouiller** demande de garder le bouton appuyé deux secondes, à
la souris, au doigt, ou avec la touche Espace ou Entrée : un clic perdu ne suffit pas.

| Quand c'est verrouillé | |
|---|---|
| **Refusé** | créer, modifier ou effacer une vue, un widget, un bloc, un projecteur, une mémoire, un périphérique, une séquence, un projet ; importer un projet, un son, une image ou une vidéo ; restaurer une version ; lancer une macro depuis sa page ; enregistrer dans le simulateur |
| **Permis** | tout ce qui se fait depuis le Player ; répondre à un [signal](signaux.md) depuis un téléphone ; les contrôleurs MIDI, l'OSC, les horaires ; déclencher un widget, lancer ou arrêter une séquence depuis leur page ; ouvrir et exporter |

À savoir :

- Le verrou vaut pour **tous les projets et tous les écrans** reliés à ce padloom2, et reste en place si
  padloom2 redémarre.
- Un pad qui **enregistre ou corrige une mémoire** marche toujours : c'est un geste de spectacle.
- L'éditeur reste ouvert et ses boutons ne sont pas grisés. Un geste refusé affiche « Spectacle
  verrouillé » en rouge. Un widget déplacé peut **sembler** avoir bougé : recharge la page, il est resté
  à sa place.
- **Il n'y a pas de code.** Toute personne qui ouvre padloom2 sur le réseau peut déverrouiller, et peut
  déclencher un pad. Contre ça, garde un réseau Wi-Fi réservé à la régie.
- Si padloom2 signale que le verrou ne tiendra que jusqu'au prochain redémarrage, c'est qu'il n'a pas pu
  écrire à côté de sa base (disque plein, dossier protégé). Le verrou est bien mis en attendant.

L'état du verrou est un fichier vide, `spectacle-verrouille`, à côté de la base. S'il devient impossible
de déverrouiller depuis la page : arrête padloom2, efface ce fichier, relance.

**Supprimer `packs/verrou/` retire le verrou**, même s'il était mis.
