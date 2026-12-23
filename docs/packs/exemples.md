# Pack `exemples` — Le projet d'exemple

Un projet nommé **Exemples** : des régies prêtes à jouer, une par usage, et une vue *Accueil* qui mène
aux autres. Ouvre les blocs d'un bouton pour voir comment il est fait, ou pars d'une vue pour bâtir la tienne.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Widgets | aucun |
| Au premier lancement | le projet *Exemples*, avec ses vues, ses projecteurs, ses mémoires, ses sons et son plateau en 3D |

| Vue | Ce qu'elle montre |
|---|---|
| **Accueil** | ouvrir une régie avec un pad, ce qui arrête la précédente. *Coulisses* s'ouvre sans rien arrêter |
| **Théâtre** | une pièce en quinze passages menée au GO : la conduite, sept projecteurs, six lumières avec un temps de montée et un de descente, la pluie et la musique, les bruitages, un éclair avec son tonnerre, le signal et les messages vers les coulisses, le chronomètre, le général et le noir |
| **Coulisses** | la tablette du régisseur plateau, à côté de la scène : la pièce de *Théâtre* à suivre passage par passage, la lumière en place, les messages avec la régie, trois postes à prévenir, la liste de contrôle avant l'ouverture, la durée, l'heure et l'entracte |
| **Concert** | la lumière d'un groupe jouée en direct : six faisceaux, dix couleurs pour les projecteurs choisis, six morceaux enchaînés au GO, trois effets, une lyre à orienter |
| **Soirée** | une fête dans une salle des fêtes, menée sans être technicien : quatre lumières, la liste des musiques, un volume, une annonce au micro, et tout éteindre |
| **Pupitre lumière** | créer ses mémoires de lumière : les douze projecteurs et leurs faisceaux, l'intensité, sept couleurs et trois faders pour les autres, la lyre, le mode aveugle, le repérage, et douze mémoires à enregistrer, corriger et rappeler |
| **Son** | les sons d'un spectacle : quatre musiques qui s'enchaînent en fondu, quatre ambiances répétées sans fin, six bruitages, un fader et un vumètre par groupe, le spectre et l'égaliseur des musiques, le lecteur, le minuteur d'entracte et l'heure |
| **DJ** | deux platines face à face, chacune avec sa liste de morceaux, sa vitesse, son tempo, sa forme d'onde, son spectre, son égaliseur, son filtre, son écho, sa réverbération, ses repères et sa boucle ; au milieu, le croisement, le calage et l'arrêt |
| **Spectacle sur bande** | un numéro d'une minute mené par une séquence : la musique, l'intensité, la face et les couleurs des six projecteurs, à la seconde près ; lancer, mettre en pause, reprendre, arrêter, repartir d'une des quatre parties, et une lumière d'attente en boucle |
| **Projection** | un conte dont le décor est projeté : l'écran du public en grand, six tableaux en images et en vidéos, les paroles d'un chant en surtitres, la lumière du conteur et du plateau, et deux noirs |
| **Contrôleur à pads** | une grille de pads et neuf faders, disposés comme sur un contrôleur du commerce : huit ambiances de lumière, huit effets, six bruitages et un éclair, quatre musiques, quatre ambiances sonores, cinq couleurs pour chacun des six projecteurs, et leurs niveaux |
| **Régie de poche** | la régie d'une petite salle sur un téléphone tenu droit : l'heure, le minuteur d'entracte, trois faisceaux, six ambiances, le général, le noir et le GO |

À savoir :

- **S'en servir** : le site montre une représentation entière, en images et en vidéo, avec
  [Concert](https://padloom.fr/exemple-concert.html), [Son](https://padloom.fr/exemple-son.html),
  [Spectacle sur bande](https://padloom.fr/exemple-bande.html), [Régie de poche](https://padloom.fr/exemple-poche.html),
  [Coulisses](https://padloom.fr/exemple-coulisses.html), [Pupitre lumière](https://padloom.fr/exemple-pupitre.html) et
  [Soirée](https://padloom.fr/exemple-soiree.html).
- **Seulement sur une installation neuve.** Si padloom2 contient déjà une vue, un périphérique ou un
  objet déclaré, rien n'est ajouté.
- **Une seule fois.** Modifie le projet ou supprime-le : il ne revient pas, et une mise à jour ne le
  change pas.
- **Rien ne part sur le réseau** : le périphérique *Lumière (exemple)* vise l'adresse `127.0.0.1`, c'est-à-dire
  cet ordinateur. Pour essayer sur de vrais projecteurs, change son adresse dans *Déclarer → Périphériques*, puis
  les canaux dans *Déclarer → Projecteurs*.
- **Voir la lumière en 3D** : les douze projecteurs sont accrochés dans *Construire → Simulateur*. Touche **Direct ↗** : la page
  montre le plateau éclairé par ce que tu joues. Garde-la à côté du Player, ou sur un second écran. En bas, *Groupe*,
  *Comédiens*, *Conteur* et *Plateau nu* changent qui est sur scène, pas la lumière. La lyre y vise toujours le centre : son
  orientation ne s'y voit pas.
- **L'accueil fait place nette.** Ouvrir une régie depuis *Accueil* arrête les sons et les séquences des exemples, éteint
  leurs projecteurs et remet le général à 100 % ; la vue s'ouvre au bout d'une seconde. Le général règle toute la
  sortie DMX, donc aussi celle de tes autres projets. Pour garder ce qui joue, ouvre la vue depuis *Construire → Vues*, sauf
  *Pupitre lumière*, qui part toujours de zéro la première fois.
- **Son** : une musique ou une ambiance remplace la précédente ; les bruitages se superposent, et leur fader les règle
  tous. Chaque son part à son propre volume, et le fader de son groupe s'y place. *Annonce* baisse la musique et l'ambiance pour parler au micro ;
  un second appui les remonte. L'égaliseur ne règle que les musiques, et revient à plat à chaque nouvelle musique.
- **DJ** : touche un titre dans la liste d'une platine, puis *LECTURE*. Un second appui met en pause, un troisième reprend.
  Un titre touché pendant qu'un autre joue attend *LECTURE*, sans rien couper. *Croisement* passe d'une platine à l'autre :
  à gauche la A, à droite la B, au milieu les deux. *Vers A* et *Vers B* le tournent en huit secondes ; reprends le bouton
  à la main pour arrêter.
  Le site montre comment on s'en sert : [DJ](https://padloom.fr/exemple-dj.html).
- **DJ, tes musiques** : les listes s'ouvrent sur le dossier `exemples/musiques`. Touche **‹** pour aller dans les tiens, ou
  change le *Dossier de départ* de chaque liste dans l'éditeur : le même pour les deux, ou une playlist par platine.
- **DJ, les repères** : *Repère 1*, *2* et *3* retiennent un endroit du morceau au premier appui, et y sautent ensuite. Ils
  sont gardés pour chaque morceau, même après un redémarrage, et perdus si tu renommes le fichier. *Effacer*, puis un
  repère, le retire.
- **DJ, la boucle** : *Boucle* marque le début, puis la fin ; un troisième appui laisse le morceau continuer.
- **DJ, la vitesse** : le fader *Vitesse* va de −16 à +16 %, et la hauteur du son suit. Quand le tempo du morceau est connu, le
  fader affiche celui qu'on entend, en battements par minute. Un nouveau morceau repart à sa vitesse normale ; *À plat* ne
  change pas la vitesse.
- **DJ, le tempo** : pendant que le morceau joue, tape *Tempo* sur chaque temps. Le tempo s'affiche au quatrième appui ;
  continue jusqu'à une vingtaine, il devient plus juste à chaque fois. S'il est proche d'un nombre entier, il est arrondi
  tant que tes appuis ne prouvent pas le contraire. Deux secondes sans taper, et le prochain appui recommence le compte. Le pad
  allumé dit que le tempo est connu ; il est gardé avec les repères du morceau. *Effacer*, puis *Tempo*, le retire.
  *minuit* et *plein-soleil* ont déjà le leur, 120.
- **DJ, caler deux morceaux** : les deux jouent et leur tempo est connu. *Caler B* met la platine B à la vitesse et sur le temps
  de la A, qui ne bouge pas ; *Caler A* fait l'inverse. Le pad passe au vert. Au rouge, rien n'a changé : une platine est
  arrêtée ou en pause, un tempo manque, ou l'écart dépasse la course du fader. Un morceau deux fois plus lent se cale un temps
  sur deux. Le calage déplace le morceau d'un demi-temps au plus : fais-le avant de l'amener au croisement. Un saut à un
  repère ou un geste sur une vitesse le défait : touche *Caler* de nouveau.
- **DJ, finir à l'oreille** : *Avance* et *Retard* déplacent un morceau de vingt millisecondes. Si deux morceaux calés s'écartent
  peu à peu, un des tempos est un peu faux : tape-le plus longtemps. Un morceau joué sans métronome, dont le tempo varie, ne
  reste pas calé.
- **DJ, les effets** : *Filtre* au milieu ne fait rien ; à gauche il enlève les aigus, à droite le grave. *À plat* remet
  les six réglages de la platine. Un morceau lancé depuis le début repart à plat.
- **Théâtre** : *GO* lance le passage suivant, et la phrase au-dessus dit quand. Chaque pad se lance aussi à la main : la
  conduite se recale dessus. *Orage* déclenche l'*Éclair*, que tu peux relancer seul. *Fondu son* arrête la musique ou la
  pluie en quatre secondes ; *NOIR* les éteint avec la lumière. Un nouveau bruitage coupe le précédent.
  Le site montre une représentation entière : [Théâtre](https://padloom.fr/exemple-theatre.html).
- **Théâtre, prévenir les coulisses** : sous la conduite, *Prépare-toi* et *Top* vont au téléphone ouvert sur `/p/signaux`, poste
  *Plateau* ([comment faire](../user-guide.md#prévenir-les-coulisses-sans-parler)). Dessous, quatre messages tout prêts vont à la
  tablette ouverte sur *Coulisses*, et les siens arrivent là ([comment faire](../user-guide.md#échanger-des-messages-avec-les-coulisses)). Les téléphones des
  coulisses les reçoivent aussi, et leur bouton *Problème* s'affiche là, avec le nom du poste.
  Sans téléphone ni tablette, tu lis *Aucun téléphone* et *Personne en face* : la pièce se joue quand même.
- **Spectacle sur bande** : *Aube*, *Route*, *Fête* et *Retour* lancent le numéro à cet endroit, pratique en répétition.
  *STOP* baisse la musique et laisse le plateau éclairé, pour ne pas mettre l'artiste dans le noir ; *NOIR* arrête et éteint
  tout. En pause, un chenillard ou une vague en cours continue sur place.
- **Spectacle sur bande, le recaler** : ouvre *Déclarer → Séquences*, *Le voyage*, pour déplacer une lumière sur la musique.
  La longueur d'un bloc de couleur ou d'intensité est la durée de son fondu.
- **Coulisses, à côté d'une autre régie** : ouvre d'abord *Théâtre* sur l'ordinateur, puis *Accueil* sur la tablette, et touche
  *Coulisses*. Le son, la lumière et les autres écrans ne changent pas ; seuls les écrans qui montrent l'accueil passent aux
  coulisses. L'inverse n'est pas vrai : ouvrir une autre régie depuis l'accueil change tous les écrans, la tablette comprise.
- **Coulisses, suivre la pièce** : la liste suit *Théâtre* : le passage lancé par la régie y passe en cours, avec la phrase qui
  annonce la suite. Elle n'a pas de GO, rien ne part de la tablette. Ouvre-la avant le début : en cours
  de pièce, elle ne montre rien jusqu'au prochain GO, et les passages lancés page fermée restent décochés. *Repartir du début* se
  touche sur chaque écran. Les faisceaux montrent la lumière en place.
- **Coulisses, les signaux** : *Régie*, *Jardin* et *Cour* sont trois postes. Chacun ouvre `/p/signaux` sur un téléphone et choisit
  le sien ([comment faire](../user-guide.md#prévenir-les-coulisses-sans-parler)). Un téléphone posé en régie reçoit donc les
  signaux et les messages du plateau, et y répond. L'autre sens, de la régie vers le plateau, part de *Théâtre*.
- **Coulisses, les messages** : *Prêt*, *Attends*, *Problème* et *Retard 5 min* partent vers *Théâtre*, signés *Plateau*, et ses réponses
  arrivent au même endroit. *Personne en face* : *Théâtre* n'est ouverte sur aucun écran. Pour échanger avec une autre régie de
  ce projet, ajoute-lui un widget *Messages* nommé « Régie ».
- **Coulisses, la liste de contrôle** : les coches restent si la page se recharge. *Repartir du début* les efface pour la
  représentation suivante. *Durée* est le même chronomètre que dans *Théâtre* : lancé d'un côté, il tourne des deux.
  *Entracte* ne vaut que pour cette tablette, et repart de quinze minutes si la page se recharge.
- **Projection** : l'écran affiché dans la vue est la page de l'écran du public. Pour projeter, ouvre la même page sur le
  vidéoprojecteur (*Déclarer → Projection*, *Ouvrir l'écran*) : les deux montrent la même chose. *Déclarer → Projection*
  compte alors un écran de plus que ceux de la salle.
  Le site montre comment on s'en sert : [Projection](https://padloom.fr/exemple-projection.html).
- **Projection, les tableaux** : *Le départ* s'arrête sur sa dernière image, *La mer* tourne sans fin, *Le phare* finit au
  noir. Les vidéos sont muettes. *SUIVANT* fait avancer les surtitres. *Image noire* garde le surtitre ; *NOIR* éteint
  l'image, le surtitre et la lumière.
- **Les sons sont fabriqués par padloom2** au premier démarrage et rangés dans le dossier `exemples` de tes sons :
  17 fichiers, 18 Mo en tout. Les trois images et les trois vidéos (moins de 1 Mo) vont dans le dossier `projection`.
- **Concert** : à l'ouverture, tous les projecteurs sont choisis. Touche un *Par* pour le retirer du choix ou l'y
  remettre, puis une couleur ; le fader *Sélection* règle leur intensité. *NOIR* éteint les six projecteurs et arrête
  l'effet, pas la face ni la lyre, que leurs faders tiennent. L'orientation de la lyre ne se voit pas sur les
  faisceaux : ses valeurs (`pan` et `tilt`) se lisent dans *Déclarer → Table lumière*.
- **Soirée** : touche une lumière, elle s'installe en trois secondes ; *Danse* ondule doucement, sans jamais clignoter. Touche une musique :
  elle remplace l'autre en fondu, et toucher celle qui joue déjà ne la relance pas. À la fin d'un morceau, choisis le suivant : la liste
  ne s'enchaîne pas seule.
- **Soirée, parler au micro** : *Annonce* baisse la musique à un cinquième de son volume, un second appui la remonte. Le bouton
  reste orange tant que l'annonce dure, même si tu changes de musique. Il ne touche pas au micro, branché à part, sur ta sono.
- **Soirée, tout éteindre** : garde le bouton appuyé une seconde ; relâché avant, rien ne se passe. La musique et la lumière
  s'éteignent en trois secondes, et l'annonce en cours s'arrête. Prévois un autre éclairage pour la sortie du public. Le volume, lui, ne saute jamais : il glisse
  jusqu'à ton doigt.
- **Soirée, tes musiques** : la liste s'ouvre sur le dossier `exemples/musiques`. Touche **‹** pour aller dans les tiens, ou change son
  *Dossier de départ* dans l'éditeur. Ouvre la vue sur un seul écran : un second, ouvert après, ne montre ni la musique choisie ni le
  volume en place avant le geste suivant.
- **Pupitre lumière, faire une mémoire** : touche les projecteurs à régler, ou un groupe, puis monte *Intensité* et choisis une
  couleur. Un pad allumé est un projecteur choisi ; *Aucun* les retire tous. Touche ensuite *ENREGISTRER*, puis une mémoire :
  elle prend ta lumière et la couleur qui y domine. Un second appui sur *ENREGISTRER* renonce.
- **Pupitre lumière, ses mémoires** : elles ne servent qu'à cette vue ; enregistrer ici ne change aucune autre régie. *Mém. 1* à
  *Mém. 6* sont déjà faites, les six autres sont vides et ne rappellent rien. Enregistrer sur une mémoire pleine la remplace, sans
  retour possible. Chacune tient les douze projecteurs, même éteints : elle donne toujours la même lumière. Le rappel fond en
  deux secondes, et la mémoire en place reste éclairée.
- **Pupitre lumière, corriger** : rappelle une mémoire, retouche un projecteur, touche *CORRIGER* : seule la retouche entre dans la
  mémoire éclairée. Le bouton passe au vert ; au rouge, rien n'a été retouché ou aucune mémoire n'est en place.
- **Pupitre lumière, en aveugle** : après *AVEUGLE*, les réglages et les mémoires ne changent plus la salle, et les faisceaux de la
  vue montrent toujours la salle. Enregistre ce que tu prépares, ou envoie-le avec *Appliquer*, en deux secondes. *Annuler* l'oublie, mais
  garde les mémoires déjà enregistrées.
- **Pupitre lumière, repérer** : *REPÉRER* met les projecteurs choisis en blanc à fond, en salle, même en aveugle. Le repérage suit
  ton choix : touche les projecteurs l'un après l'autre pour les trouver. Un second appui rend la lumière d'avant.
- **Pupitre lumière, repartir** : *TOUT À ZÉRO* éteint les douze projecteurs, les remet en blanc et recentre la lyre. En aveugle, il ne
  vide que ce que tu prépares ; pour un noir immédiat, baisse *Général*. Après un rappel, les faders restent sur ton dernier geste.
  Pour reprendre une de ces mémoires dans ta régie, pose un pad *Rappeler une mémoire* dans ce projet : elles s'appellent
  *Pupitre : mémoire 1* à *12*.
- **Contrôleur à pads** : le pad allumé est celui qui est en place. Une couleur touchée sur un projecteur éteint le rallume ;
  *Tous* la donne aux six. Un effet remplace le précédent, *STOP effet* rend la lumière d'avant. *Fondu* baisse la musique ou
  l'ambiance de sa colonne en cinq secondes. *Annonce* marche comme dans *Son*.
  Le site montre comment on s'en sert : [Contrôleur à pads](https://padloom.fr/exemple-pads.html).
- **Contrôleur à pads, relier le tien** : aucun bouton n'est relié d'avance, car les numéros changent d'un modèle à l'autre.
  Relie-les un par un : ouvre la page de blocs du bouton, bloc *Déclencheur*, *Apprendre*.
  Un contrôleur dont les pads s'éclairent suit alors les couleurs de l'écran. Un fader physique ne fait rien tant qu'il
  n'a pas rejoint le niveau affiché.
- **Régie de poche** : *GO* passe les six ambiances dans l'ordre, puis recommence. Une ambiance se lance aussi à la main,
  sans déplacer le GO.
- Les **sons**, eux, sortent sur la sortie audio de l'ordinateur.

**Supprimer `packs/exemples/`** ne retire pas le projet déjà ajouté : il est à toi.
