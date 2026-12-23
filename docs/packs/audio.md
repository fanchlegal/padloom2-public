# Pack `audio` — Son

Lecture de fichiers par groupe, avec fondus, boucles et retour de progression vers les widgets. Apporte un type d'entité « virtuel » (`audio_channel` : les groupes déjà utilisés dans les flows, pas une table) et le magasin de fichiers que l'export de projet emporte.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (22) | `audio_bank_play`, `audio_crossfade`, `audio_delay`, `audio_eq_high`, `audio_eq_low`, `audio_eq_mid`, `audio_excerpt`, `audio_fade_in`, `audio_highpass`, `audio_loop_clear`, `audio_loop_mark_end`, `audio_loop_mark_start`, `audio_lowpass`, `audio_output`, `audio_play_chosen`, `audio_preload`, `audio_reverb`, `audio_seek`, `audio_set_volume`, `audio_speed`, `audio_stop`, `audio_toggle` |
| Widgets | `audioplayer`, `meter`, `soundlist`, `spectrum`, `spectrumcell` |
| Pages | `/p/audio` (sortie matérielle, un réglage par ordinateur ; niveau des sons du projet) |
| Types d'entité | `audio_channel` (virtuel : listable, pas éditable) ; `audio_level` : une correction de volume acceptée, `{ sound, gain_db }` |
| Champs | `audio_file_select` — navigateur de fichiers + import, seule exception au vocabulaire figé (R1) |
| État live | `live.pack.audio` — `{ progress, stack }` (`live.ts`) ; chaque progression porte son niveau global et ses dix bandes |
| Façade `pl` | `pl.audio.play`, `pl.audio.fade_in`, `pl.audio.crossfade`, `pl.audio.play_excerpt`, `pl.audio.stop`, `pl.audio.position`, `pl.audio.heard`, `pl.audio.set_speed`, `pl.audio.speed`, `pl.audio.set_volume`, `pl.audio.set_lowpass`, `pl.audio.set_highpass`, `pl.audio.set_eq_low`, `pl.audio.set_eq_mid`, `pl.audio.set_eq_high`, `pl.audio.set_delay`, `pl.audio.set_reverb`… |
| Magasin de fichiers | les sons entrent dans l'archive de projet via `register_file_store` |

Tout est dans `packs/audio/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Les fichiers.** WAV, FLAC, AIFF, MP3 et OGG. À l'import, le fichier est ouvert : un M4A, un M4A renommé en MP3
ou un fichier abîmé est refusé, avec la marche à suivre. Renommer ou déplacer un fichier ou un dossier réécrit son
chemin dans tous les blocs, de tous les projets, des séquences, des modèles de vue et des versions gardées ; les
scripts qui écrivent ce nom sont listés, pas modifiés. Le mode d'emploi est dans le
[guide](../user-guide.md#10-le-son).

**La sortie son.** Un choix par ordinateur, noté par le nom de l'appareil dans `sortie-audio.json`, à côté de la
base. Il ne part ni avec un projet ni dans les sauvegardes automatiques. Deux appareils du même nom ne se
distinguent pas : le premier de la liste est pris. Pendant que padloom2 tourne, la liste des appareils est celle de
son premier usage : relance-le après avoir branché une carte son.

**Pad de banque de chansons.** Un pad portant `audio_bank_play` est rouge en lecture, orange en pause,
puis reprend sa `style.color` (noir sans couleur). L'écran le fait depuis `live.pack.audio` ; le bouton
physique depuis `engine._led_state`, qui passe par `extensions.led_set` (le pack ne connaît pas le MIDI).
Pas de clignotement pour l'instant.

**Le niveau des sons.** La page mesure le niveau perçu de chaque son du projet et propose de l'amener à
−18 LUFS. La mesure suit la recommandation UIT-R BS.1770 : le signal est pondéré comme l'oreille, découpé en
blocs de 400 ms, et les blocs silencieux ou très en dessous des autres sont écartés. Un son mono compte comme un
stéréo aux deux côtés identiques, puisqu'il sort des deux enceintes. Un son est renforcé jusqu'à une crête de
−1 dB au plus, et un écart de moins de 0,5 dB n'est pas proposé.

Une correction acceptée est rattachée au contenu du fichier, pas à son nom ; elle s'applique au décodage, donc à
tous les blocs, avant le volume, les fondus et les effets. Le vumètre et le spectre en tiennent compte ; la forme
d'onde du lecteur, non. Un *EQ* poussé sur un son renforcé peut le faire saturer, comme sur un morceau déjà fort.
Le mode d'emploi est dans le [guide](../user-guide.md#mettre-les-sons-au-même-niveau).

**La liste de sons.** `soundlist` lance son flow avec `file`, le chemin du son touché dans la bibliothèque, et le bloc
`audio_play_chosen` le joue. La commande `choisi` (`await pl.widget("Morceaux").emit("choisi", file="musiques/a.flac")`)
montre un son comme choisi sans rien lancer. Un écran ouvert ensuite ne la reçoit pas.

**Les fondus.** *Lecture en fondu* monte un son du silence à son volume, *Fondu enchaîné (audio)* croise
le son en cours et le nouveau. Un groupe n'a toujours qu'**une** lecture, la nouvelle : c'est elle que
montrent les widgets, et que règlent le volume, les filtres, le déplacement et les boucles. L'ancienne
finit de descendre de son côté et se termine seule au silence ; un arrêt, *Panic* ou une pause la
concernent encore, et baisser le volume la baisse aussi. À mi-parcours, chacun des deux sons est à
−3 dB : on n'entend pas de creux entre deux musiques. Deux morceaux déjà au maximum peuvent saturer un
peu à cet endroit : baisse le volume des blocs si tu l'entends.

**Les extraits.** *Lecture d'un extrait* joue un passage d'un fichier, une ou plusieurs fois, ou sans fin
avec 0 lecture. Les cinq dernières millisecondes d'une lecture glissent vers le début de la suivante : la
durée du passage ne change pas, son attaque non plus, et un son continu ne marque aucun creux. Le départ
au milieu d'un fichier, la dernière fin et un arrêt net sont adoucis de la même durée, effets compris.
*Sauter à* et une mise en pause coupent net, comme sur les autres sons. Rien ne joue hors du passage :
un déplacement plus loin que ses bornes y est ramené. **Fondu** fait monter la première lecture depuis le
silence, les suivantes s'enchaînent au volume.

**Spectre.** Un widget `spectrum` montre le contenu en fréquences du groupe de lecture qu'il
surveille, de 22 Hz à 18 kHz. **Trente tiers d'octave** sont mesurés ; le champ **Nombre de
colonnes** choisit sur combien de barres les afficher, de 1 à 30 — en dessous de trente, les bandes
voisines sont regroupées et chaque barre prend le niveau de la plus forte, pour qu'une pointe
étroite reste visible. La colonne la plus à gauche est la plus grave.

Les nombres qui divisent trente (1, 2, 3, 5, 6, 10, 15, 30) donnent des colonnes de largeur égale ;
les autres font des groupes légèrement inégaux, sans jamais perdre ni compter deux fois une bande.

À **une** colonne tu obtiens une seule barre pour tout le spectre. Ça ressemble au vumètre sans
être la même mesure : le vumètre lit le pic réel du signal, le spectre lit l'énergie d'une analyse
en fréquences. Garde le vumètre quand c'est le niveau qui t'intéresse.
Il n'analyse que ce que padloom joue lui-même — pas le son d'une autre application ni une entrée
micro. Deux variables d'environnement le calent sur un vrai répertoire :
`AUDIO_SPECTRUM_FLOOR_DB` (60 par défaut : le niveau à partir duquel une barre commence à monter)
et `AUDIO_SPECTRUM_TILT_DB` (3 par défaut : les aigus étant plus faibles que les graves dans une
musique, chaque octave est relevée de 3 dB de plus que la précédente — sans quoi le haut du spectre
ne bougerait jamais).

**Le spectre sur des pads.** Une *Case de spectre* est un pad ordinaire qui regarde **une** colonne
et s'allume à partir d'**un** palier (1 en bas, 8 en haut). Toutes les cases d'une même grille
portent le même *Colonnes de la grille* — 8 pour une grille 8×8 — et c'est ce qui fait qu'elles
découpent le spectre de la même façon que le widget Spectre. Huit cases empilées font une barre,
dix colonnes font le spectre. Chaque case a deux couleurs : allumée et éteinte — prends une
couleur éteinte sombre (`#1a1a1a`) pour qu'elle reste visible à l'écran tout en éteignant la LED.
Une case qui porte un déclencheur MIDI s'allume aussi sur le contrôleur ; sans déclencheur, elle
ne vit qu'à l'écran. Rien n'est envoyé au contrôleur tant qu'aucun Player n'affiche la vue.

**La vitesse.** *Vitesse au fader (audio)* accélère ou ralentit la lecture en cours, comme le fader d'une platine : la
hauteur du son monte ou descend avec. Fader au milieu, la vitesse est normale. **Course** donne l'écart à chaque bout,
8 % par défaut, 50 % au plus. Autour du milieu, une petite zone rend exactement la vitesse normale.

- Les boucles, les repères, les extraits, *Sauter à* et la position restent comptés dans le fichier : une boucle de quatre
  temps garde ses quatre temps. Les fondus, l'écho et la reverb gardent leur durée réelle.
- Le lecteur donne la position dans le morceau et le temps qu'il reste vraiment à attendre.
- Les sons superposés d'un groupe ont tous la même vitesse. Un son qui part en fondu garde la sienne.
- Un nouveau son repart à la vitesse normale.
- À vitesse normale, le fichier sort tel quel. Sinon, l'extrême aigu, au-dessus de 18 kHz, s'affaiblit un peu.

Changer la vitesse sans changer la hauteur n'est pas possible.

**Les filtres.** Deux blocs, *Passe-bas au fader* et *Passe-haut au fader*, prennent l'ouverture
du filtre dans la valeur du fader qui les déclenche. **Fader en haut veut toujours dire « laisse
passer »** : le passe-bas descendu ne garde que le grave, le passe-haut descendu fait disparaître
le grave. C'est le geste d'un filtre de platine.

**Les deux se cumulent, et c'est comme ça qu'on fait un passe-bande** : pose les deux blocs sur le
même groupe de lecture, sur deux faders, et tu règles séparément chaque bord de la bande qui passe.
Il n'y a pas de bloc « passe-bande » — il serait moins souple.

Le vumètre et le spectre montrent ce qu'on **entend**, filtres compris. À l'instant où un filtre se
ferme d'un coup (par script, pas au doigt), le son peut brièvement dépasser son niveau d'origine
pendant une cinquantaine de millisecondes : c'est le comportement d'un filtre qu'on balaie.

**L'égaliseur.** Trois blocs, *EQ grave*, *EQ médium* et *EQ aigu*, un par bande, comme les
trois boutons d'une table de mixage DJ. Le bouton qui les déclenche règle le gain de sa bande :

| Bouton | Effet |
|---|---|
| au milieu (0,5) | son intact |
| tout à gauche (0) | la bande descend de 24 dB : elle disparaît presque |
| tout à droite (1) | la bande monte de 6 dB, pas plus — au-delà, un morceau déjà fort sature |

Le grave agit sous ~200 Hz, le médium autour de 1 kHz (la voix), l'aigu au-dessus de ~4 kHz.
L'égaliseur se cumule avec les filtres, l'écho et la reverb, et le vumètre et le spectre le
montrent. Comme les autres effets, il agit **sur un groupe de lecture**, pas sur toute la sortie :
pour égaliser plusieurs groupes, il faut un bloc par groupe.

**L'écho et la reverb.** Deux blocs de plus, *Écho au fader* et *Reverb au fader*. Le fader règle
la **quantité** d'effet : en bas rien du tout, en haut le maximum. Le son sec passe toujours en
entier — l'effet s'ajoute par dessus, il ne remplace pas.

Ce qui se règle dans le bloc, parce que ça ne se change pas en jouant :

| Écho | |
|---|---|
| Retard | le temps entre deux répétitions, de 1 à 2000 ms. 375 ms, c'est la croche pointée à 120 battements par minute |
| Répétitions | ce que chaque répétition garde de la précédente. 0 % = une seule, 95 % = une queue très longue |

| Reverb | |
|---|---|
| Taille | la longueur de la queue : 0 % tient un peu moins d'une seconde, 60 % environ une seconde et demie, 90 % quatre secondes |
| Amortissement | à quelle vitesse la queue perd ses aigus. 0 % = brillante, 100 % = sourde, comme une pièce meublée |

Les effets s'enchaînent dans cet ordre : **filtres, puis écho, puis reverb** — comme sur une
console. Ce qui est filtré part donc en écho, et pas l'inverse.

Fader d'effet à fond sur un morceau déjà au taquet, le niveau monte un peu : baisse le volume du
groupe plutôt que de chercher un réglage.

**Supprimer `packs/audio/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).
