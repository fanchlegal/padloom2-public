# Pack `hue` — Hue

Un `kind` de Device (`hue_bridge`), un type d'objet (`hue_light`), et deux blocs pour régler la
luminosité et l'allumage de lampes Philips Hue.

## Ce qu'il apporte

| | |
|---|---|
| Blocs (2) | `hue_set_brightness`, `hue_set_power` |
| Types d'entité | `hue_light` |
| Pages | `/p/hue-lights` |
| Kinds de Device | `hue_bridge` |
| Façade `pl` | `pl.hue.set_brightness`, `pl.hue.set_power` |

Tout est dans `packs/hue/` — backend et frontend du même pack dans le même dossier, comme les
autres packs. **Supprimer `packs/hue/` retire tout ça proprement** : le noyau ne le nomme nulle
part (`python3 .dev/check_core_is_generic.py`).

## Luminosité et allumage, deux blocs séparés

Une lampe Hue garde sa luminosité en mémoire même éteinte : régler `bri` à 40 % sur une lampe
éteinte ne l'allume pas, mais c'est à ce niveau qu'elle repartira. C'est exactement ce que
séparent les deux blocs (invariant 3 — un champ ne doit jamais changer ce qu'une brique fait) :
`hue_set_brightness` ne touche qu'au niveau, `hue_set_power` n'allume ou n'éteint jamais à un
niveau différent de celui déjà réglé. Une lampe qu'on veut toujours à la même luminosité, mais
allumée le soir et éteinte le matin (par exemple via le pack `scheduler`), se pilote avec un seul
`hue_set_brightness` posé une fois et deux `hue_set_power` sur des horaires différents.

Les deux blocs acceptent **plusieurs** lampes à la fois (champ `lights`) : c'est le groupement —
pas de notion de pièce ou de groupe séparée, un même bloc visant plusieurs lampes suffit.

## Appairer un bridge

Un bridge Hue ne délivre sa clé API que dans les secondes qui suivent un appui sur son bouton
physique. Le formulaire du périphérique **Bridge Hue** porte un bouton **Appairer** : appuie sur
le bridge, clique dans la foulée, la clé se range dans le champ *Clé API*. Une clé déjà obtenue
autrement (une autre appli, un appairage précédent) peut aussi être collée à la main.

## Déclarer une lampe

Les lampes (`hue_light`) se déclarent depuis une page dédiée (`/p/hue-lights`, pas le formulaire
générique d'entités) : elle interroge le bridge en direct (`GET /api/hue/devices/{id}/lights`) et
propose les lampes qu'il expose au moment de la création, plutôt que de faire taper un identifiant
à l’aveugle.
