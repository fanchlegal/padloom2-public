# Pack `signaux` — Signaux

Prévenir les coulisses sans parler. La régie envoie **Prépare-toi**, puis **Top** ; en coulisses, tout l'écran
d'un téléphone change de couleur, avec le mot écrit en grand. Un doigt sur l'écran répond **Prêt**. Le téléphone reçoit
aussi les messages de la régie, et peut lui signaler un **Problème**. L'usage, pas à pas : [guide, §9](../user-guide.md#prévenir-les-coulisses-sans-parler).

Quand les coulisses ont un écran avec une vue de padloom2, une tablette par exemple, le widget **Messages** échange
des messages tout prêts dans les deux sens : [Messages](#messages).

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Widgets (2) | `signal` (Signal) : un poste, et ses trois boutons ; `messages` (Messages) : quatre messages tout prêts, dans les deux sens |
| Page | `/p/signaux`, au menu *Déclarer → Signaux* : sur un ordinateur ou une tablette, un QR code par poste ; sur un téléphone, le choix du poste, puis les signaux, les messages et le bouton **Problème** |
| Routes | `/api/signaux/postes`, `/api/signaux/reseau`, WebSocket `/ws/signaux/regie`, `/ws/signaux/telephone` et `/ws/signaux/messages` — [api.md](../api.md#signaux) |

## Signal

**Un poste** est un nom dans un projet. Le widget n'a pas d'autre réglage.

- Deux widgets du même nom dans un projet, même dans deux vues, sont **le même poste**. Majuscules et espaces
  autour du nom ne comptent pas.
- Deux projets qui ont chacun un poste « Cour » ne se mélangent pas. La page du téléphone propose les postes de
  tous les projets, avec le nom du projet s'il y en a plusieurs.
- Un poste renommé ou effacé est annoncé sur le téléphone : « Le poste « Cour » n'existe plus ».

**Les QR codes**

Un code par poste, qui ouvre directement ce poste. Toucher un code ouvre le poste sur l'écran où l'on est.

- Page ouverte par une adresse réseau, en HTTP ou en HTTPS : les codes gardent cette adresse.
- Page ouverte en `localhost` : ils prennent l'adresse réseau de l'ordinateur, après avoir vérifié que padloom2 y répond.
  Sinon, il n'y a pas de code, et la page dit quoi faire.
- Un poste renommé change de code. Un poste ajouté apparaît quand on revient sur la page.

**Ce que montre le téléphone**

| | |
|---|---|
| Noir, « En attente » | rien à faire |
| Orange, « Prépare-toi » | toucher l'écran répond **Prêt**. L'orange reste jusqu'au top ou à l'annulation |
| Vert, « Top » | c'est maintenant. Au bout de dix secondes, l'écran repasse au noir et dit depuis quand le top est passé |
| Bleu, ou rouge pour « Problème » | un [message](#sur-le-téléphone) : toucher l'écran dit **vu** |
| Noir, « Liaison perdue » | rien ne peut arriver ni partir. La page se reconnecte seule |

**Ce que montre le widget**

| | |
|---|---|
| *Aucun téléphone* | personne n'a ouvert ce poste, ou son écran est éteint, ou il a perdu le réseau |
| *Au repos* | un téléphone est là, rien n'est envoyé |
| *Pas encore affiché* | le signal est parti, le téléphone ne l'a pas encore reçu |
| *Affiché, sans réponse* | « Prépare-toi » est sur l'écran, personne ne l'a touché |
| *Prêt* | quelqu'un a répondu |
| *Affiché* | « Top » est sur l'écran. Un top n'attend pas de réponse |
| *« Top » n'est pas parti* | l'envoi a échoué : appuie à nouveau |
| *padloom2 ne répond pas* | c'est la liaison de la régie qui est coupée |

**Un signal ancien ne passe pas pour un nouveau**

- **Prêt** vaut pour un seul envoi. Appuyer de nouveau sur **Prépare-toi** redemande une réponse.
- Un signal bloqué plus de trois secondes par une coupure n'arrive pas en retard : il est abandonné, et le widget
  dit qu'il n'est pas parti.
- Une page rechargée, ou de retour après une coupure, retrouve le signal en cours et l'âge qu'il a.
- **Si padloom2 redémarre, tous les postes repassent au repos.** Renvoie le signal.

**Deux téléphones sur le même poste** reçoivent tous les deux le signal. Le widget compte les réponses, « Prêt :
1 sur 2 », et ne passe au vert que quand tous ont répondu.

**Liaison perdue** : une coupure se voit en quatre secondes au plus, sur le téléphone comme en régie. Un téléphone
qu'on ne peut plus joindre n'est plus compté, même s'il avait répondu. Un doigt posé juste avant la coupure, que la régie n'a
pas reçu, ne répond pas plus tard : l'écran redemande de toucher.

## Messages

Pose le widget dans une vue de chaque côté, avec un nom différent : « Régie » ici, « Plateau » là-bas. Ce nom signe les
messages, et c'est le seul réglage. Compte au moins 4 cases sur 2, ou 3 sur 3.

**Envoyer** : touche **Prêt**, **Attends**, **Problème** ou **Retard 5 min**. Le bouton reste allumé tant que le message
est en place ; un autre message le remplace, *Retirer* l'enlève. Toucher de nouveau le bouton allumé renvoie le message.

**Recevoir** : le message s'affiche en grand et en couleur, avec le nom de celui qui l'envoie et son âge. Touche-le pour
dire que tu l'as vu. La couleur s'éteint alors, le mot reste lisible.

| Au-dessus des boutons, ce que devient ton message | |
|---|---|
| *Vu* | quelqu'un l'a touché en face |
| *Pas encore vu* | il est à l'écran en face, personne ne l'a touché |
| *Affiché : Cour* | seulement là : un autre poste est relié, mais ne l'a pas encore à l'écran. C'est le cas d'un téléphone qui montre un signal |
| *Pas encore affiché* | un écran est relié en face, aucun ne l'a encore affiché |
| *Pas reçu* | aucun écran en face. Il s'affichera au retour, avec son âge |
| *« Prêt » n'est pas parti* | l'envoi a échoué : appuie à nouveau |
| *padloom2 a redémarré : renvoie « Prêt »* | le message en place a été effacé |

En haut à droite, *avec Régie* donne les postes reliés, et *Personne en face* dit qu'il n'y en a aucun : page fermée, écran
éteint, réseau perdu, ou deux widgets qui portent le même nom.

- **Un message ancien se reconnaît.** S'il arrive avec plus de trois secondes de retard, après une coupure ou une page
  rechargée, il n'est pas rempli de couleur : le mot est dans un cadre en pointillés, avec son âge.
- **Un envoi bloqué plus de trois secondes** par une coupure est abandonné, et le widget dit qu'il n'est pas parti.
- **Liaison perdue** s'affiche à la place des messages, en quatre secondes au plus ; les boutons ne répondent plus. La
  page se reconnecte seule.
- **Si padloom2 redémarre**, tous les messages sont effacés.
- **Trois postes ou plus** : chacun voit les messages de tous les autres, côte à côte, et *Vu* donne les noms.
- **Deux widgets du même nom** dans un projet sont le même poste : un message touché sur l'un est vu sur les deux.
- Renommer un poste efface son message en place.
- Aucun son.

### Sur le téléphone

Un téléphone ouvert sur `/p/signaux` reçoit les messages de tous les widgets *Messages* de son projet, sauf ceux du widget qui
porte le nom de son poste. Il n'y a rien à régler.

- **Plein écran**, avec qui l'envoie et depuis quand. Bleu, ou rouge pour « Problème » : l'orange et le vert restent aux
  signaux. Un doigt dit *vu*, puis l'écran repasse au noir et garde le message en petit.
- **Un signal passe toujours devant.** Le message attend derrière, et revient après le top ou l'annulation. Plus de trois
  secondes après son envoi, il revient sur fond noir, dans un cadre en pointillés, avec son âge.
- **Plusieurs messages** se lisent l'un après l'autre, le plus ancien d'abord.
- **Un doigt répond dès qu'il se pose**, à ce qui est à l'écran à cet instant. L'écran s'assombrit aussitôt et écrit
  « envoi… », puis « ✓ Prêt : la régie le voit ». Un doigt posé moins d'un quart de seconde après un changement ne compte pas :
  personne n'a pu lire si vite. Touche de nouveau

**En régie**, le téléphone compte comme un écran de son poste. Avec une tablette et un téléphone au poste *Plateau*, tu lis
*Vu : Plateau (1 sur 2)* tant qu'un seul des deux l'a touché, et *Vu* quand les deux l'ont fait. Chaque téléphone compte à part.

**Le bouton Problème**, en bas, reste là pendant un « Prépare-toi ». Il faut le garder appuyé une seconde : un frôlement, ou un
doigt qui glisse, ne l'envoie pas. Le message s'affiche dans tous les widgets *Messages* du projet, signé *Plateau (téléphone)*,
à côté de celui de la tablette et sans l'effacer. Les autres téléphones ne le reçoivent pas.

| À la place du bouton, une fois envoyé | |
|---|---|
| *Vu : Régie* | quelqu'un l'a touché au poste *Régie*. Le nom est toujours écrit |
| *Pas encore vu. Affiché : Régie* | il est à l'écran là-bas, personne ne l'a touché |
| *Pas encore affiché* | un écran est relié, mais ne l'a pas encore affiché |
| *Pas reçu : aucun écran en face* | aucun widget *Messages* n'est ouvert. Il s'affichera au retour, avec son âge |

- **Retirer** se garde aussi appuyé une seconde. Tous les téléphones d'un poste partagent le même « Problème » : chacun le voit
  et peut le retirer, et les autres lisent qu'il a été retiré.
- **« Problème » n'est pas parti** : la liaison était coupée. Il ne partira pas plus tard, recommence.
- **Si padloom2 redémarre**, il est effacé, et le téléphone le dit.
- **Le bouton n'apparaît pas** si le projet n'a aucun widget *Messages* avec un nom : personne ne le recevrait.

## Dans les deux cas

Le pack marche quand le [spectacle est verrouillé](verrou.md). **Panic** ne touche pas aux signaux ni aux messages.

**Supprimer `packs/signaux/`** retire les deux widgets et la page.
