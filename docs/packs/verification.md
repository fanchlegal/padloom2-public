# Pack `verification` — Vérifier avant le spectacle

Une page à ouvrir avant l'arrivée du public : elle dit ce qui manque dans le projet, et où aller le
corriger.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Widgets | aucun |
| Page | *Déclarer → Vérifier avant le spectacle* |

La vérification porte sur le **projet choisi en haut à droite**. Elle se fait à l'ouverture de la page, puis
à chaque clic sur **Vérifier à nouveau** ; l'heure est affichée à côté du résultat. Elle ne lance aucun pad et
n'envoie rien, et marche aussi quand le [spectacle est verrouillé](verrou.md).

## Ce qu'elle vérifie

| | Signalé quand |
|---|---|
| **Les fichiers** | un son, une image ou une vidéo utilisé par un bloc n'est plus à sa place ; une image ou une vidéo n'est plus reconnue ; un son ne se lit pas (M4A, fichier abîmé), dans un bloc ou nommé dans un script |
| **Les blocs** | un champ à choisir est resté vide ; l'objet choisi (mémoire, projecteur, vue, périphérique, surtitres…) a été supprimé ; le bloc lui-même n'existe pas sur cet ordinateur |
| **Les séquences** | la même chose, pour les blocs de leur timeline |
| **Les widgets** | l'objet qu'ils montrent a été supprimé ; un passage d'une *Conduite* ou une touche d'un *Clavier* vise un pad qui n'existe plus |
| **Les objets déclarés** | un projecteur ou une mémoire utilise un périphérique supprimé |
| **Les adresses des projecteurs** | deux projecteurs différents se partagent des canaux sur un même périphérique ; un projecteur dépasse le canal 512 |
| **Les contrôleurs MIDI et les boîtiers DMX USB** | l'ordinateur ne les voit pas |
| **La sortie son** | celle que tu as choisie n'est pas là, ou celle qui sert ne s'ouvre pas ; seulement si le projet se sert du son |

À savoir :

- Un bloc **relié à rien** n'est pas signalé : il ne tournera jamais.
- Un champ dont l'aide commence par « Vide » peut rester vide, par exemple les projecteurs de *Régler des
  projecteurs*.
- Des projecteurs **identiques à la même adresse** ne sont pas un problème : c'est souvent voulu. Ils sont
  nommés sous **Vérifié**, au cas où l'un d'eux aurait été oublié.
- Une carte son rebranchée pendant que padloom2 tourne reste signalée jusqu'à ce que tu relances padloom2.

## Ce qu'elle ne vérifie pas

- **Les appareils du réseau** : un univers Art-Net ou une cible OSC reçoit sans jamais répondre. Les ampoules
  Hue ne sont pas interrogées non plus. La page les range sous **À essayer toi-même** : allume-les, puis
  déclenche un pad qui s'en sert.
- **Ce qu'il y a après la prise** : « branché » veut dire que l'ordinateur voit l'appareil, pas que la lumière
  s'allume ni que l'enceinte est allumée.
- **Ce que font les scripts** et les adresses web : un son absent ou un widget nommé dans un script n'est pas
  signalé.
- **L'écran du public** : c'est le widget [Écran du public](projection.md) qui dit s'il est ouvert.
- **Tout le contenu d'un son** : la page l'ouvre sans l'écouter. Un fichier abîmé en son milieu n'est pas repéré.

**Supprimer `packs/verification/` retire la page**, rien d'autre.
