# Pack `midi` — Contrôleurs physiques

Un `kind` de Device (`midi`), la sortie MIDI, l'écoute des contrôleurs (déclencheurs de `kind` « midi ») et le retour LED sur pad RGB.

C'est le **puits de retour physique** du noyau : il s'enregistre via `extensions.register_led_sink`, et un autre pack qui calcule une couleur l'allume sans jamais importer celui-ci.

Deux puits en réalité : un pour une couleur sur un widget (`register_led_sink`), un pour toute une liste d'un coup (`register_led_bulk_sink`). Le second existe pour ce qui **anime** des pads — un spectre sonore repeint des dizaines de cases par image, et un message par case fait décrocher un contrôleur réel. Tout ce qui vise le même appareil part alors dans le même message, par paquets de 16 pads.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | `midi_output` |
| Kinds de Device | `midi` — formulaire `devices/midi.svelte`, pastille `devices/icons/midi.svelte` |
| Kinds de Binding | `midi` (appui) et `midi_release` (relâchement) — éditeurs `bindings/midi.svelte` et `bindings/midi_release.svelte`, tous deux en MIDI Learn |
| Façade `pl` | `pl.midi.send` (+ ses complétions dans l'éditeur de code) |

Tout est dans `packs/midi/` — backend et frontend du même pack dans le même dossier depuis R4b
(DEC-82). Les conventions de dossier côté frontend sont listées en tête de
`frontend/src/lib/packs/components.ts` ; ce que `setup()` enregistre côté backend passe par
`backend/extensions.py`.

**Supprimer `packs/midi/` retire tout ça proprement** : le noyau ne le nomme nulle part
(`python3 .dev/check_core_is_generic.py`).

## Historique et détail

> Déplacé depuis `CAHIER_DES_CHARGES.md` §6.7 le 23/09/2026 (DEC-77).
>
> Depuis la refonte v2, la liaison est un `Binding` de `kind="midi"` (table générique du
> noyau), plus un champ `midi_binding` sur `Widget`. Le retour LED est un bloc de ce pack,
> plus un service du noyau qui lit `style.fixture_id`.

## Objectif

Objectif : garder l'écran libre de tout mapping 1:1 avec la disposition physique d'un contrôleur (Launchpad, APC Mini) tout en pouvant associer n'importe quel bouton/fader physique à n'importe quel widget à l'écran, où qu'il soit sur le canvas.

**Association ("MIDI Learn").** Un widget porte un champ optionnel `midi_binding` (`device_id` + note/CC + canal). Elle se règle par apprentissage : "Lier un contrôle physique" sur le widget → le backend écoute le prochain événement venant du Device MIDI choisi → l'opérateur appuie sur le pad (ou bouge le fader) physique → la liaison est enregistrée, sans avoir à connaître le numéro de note. La liaison vit sur le Widget, donc scopée à la Vue : le même pad physique peut être lié à un widget différent selon la Vue actuellement active pour ce contrôleur (cohérent avec "modes = Vues", DEC-06) — un bouton, plusieurs rôles selon le mode, sans mécanisme supplémentaire.

**Retour LED.** Un widget peut aussi porter un `feedback_source` optionnel (référence à un Device + canaux + rôles, même principe que le widget `light`) : la couleur qui en résulte est reflétée à l'écran **et**, si le widget a une `midi_binding` vers un pad RGB adressable, poussée en SysEx vers la LED physique. Contrairement au widget `light` à l'écran (qui doit passer par HTTP/WS jusqu'au navigateur, d'où le polling 300ms de padloom), le retour LED est backend→matériel dans le même process : il se déclenche directement quand un bloc `dmx_output` écrit sur les canaux concernés, sans polling.

L'encodage SysEx dépend du `hardware_profile` du Device (chaque famille — Launchpad X/Mini/Mk2/Pro, APC mini mk2 — a son propre protocole de LED RGB) ; ce code est repris de `midi_listener.py` dans padloom, déjà écrit et éprouvé, pas reconçu de zéro.


## Flash maintenu (MIDI-RELEASE-01)

Un bouton physique déclenche deux fois : à l'appui (`midi`) et au relâchement (`midi_release`).
Un widget peut porter les deux déclencheurs sur le même bouton — c'est ce pour quoi la table
`Binding` a été faite. Le relâchement passe `v = 0`, donc un bloc `condition` et son expression
par défaut `v > 0` sépare les deux dans le flow, sans brique dédiée :

```
Déclencheur ─▶ Condition « v > 0 » ─┬─ true  ─▶ Effet sur des canaux DMX (hold, 255)
                                    └─ false ─▶ Arrêter l'effet (revenir à la valeur d'avant)
```

L'apprentissage se fait sur l'**appui** dans les deux cas (c'est le geste naturel) : un appui et son
relâchement décrivent le même bouton, donc la même signature note/canal. Un fader ou un knob n'a pas
de relâchement — l'éditeur refuse un control_change.

Un widget sans déclencheur `midi_release` ne réagit pas quand on lève le doigt : c'est le
comportement de tous les widgets ordinaires, et celui d'avant cette tâche.

## Pas d'appui long depuis un contrôleur

Le widget *Pad (appui long)* du pack `base` ne demande de garder l'appui qu'à l'écran. Lié à un bouton physique,
il part **dès l'appui, même bref**. Ne lie pas de contrôleur à un pad que tu veux protéger
([guide](../user-guide.md#protéger-un-pad-dun-appui-involontaire)).

## Ce qu'un fader dit au flow

Un fader ou un bouton rotatif (`control_change`) passe `ctx["v"]`, sa position, et `ctx["previous_v"]`, celle
d'avant ce geste. Tous ses mouvements comptent, même ceux qui n'ont actionné aucun widget. `None` au premier
mouvement après le démarrage ou après un rebranchement.

Après le flow, la position est montrée sur le widget à l'écran. Si un bloc a écrit `ctx["shown_v"]`, c'est cette
valeur-là qui s'affiche : le geste n'a pas été suivi. Le bloc *Reprise douce d'un fader* s'en sert
([guide](../user-guide.md#éviter-quun-fader-fasse-sauter-la-lumière)).

## Ce que la refonte v2 a changé (R3/R4, fait)

- `Widget.midi_binding` est devenu `Binding(widget_id, kind="midi", config)` : un même widget peut
  maintenant porter plusieurs déclencheurs (un pad Launchpad **et** une adresse OSC).
- `Widget.feedback_source` (mort depuis DEC-47) est supprimé pour de bon.
- `backend/led_feedback.py` est devenu `packs/midi/led.py` : il garde sa couche matérielle —
  encodeurs SysEx par famille, résolution du port de sortie, batching et throttles durement acquis
  (BUG-018, BUG-020, BUG-026, BUG-027) — et perd toute notion de projecteur. Le pack `dmx` pousse
  une couleur vers une LED sans importer ce pack, via le puits `register_led_sink` (DEC-81).
- Le geste « apprendre » est la fonction d'apprentissage déclarée par ce pack pour son `kind` de
  Binding, appelée par un endpoint générique.

**Reste à faire** : les deux paragraphes « Objectif » ci-dessus décrivent encore `midi_binding` et
`feedback_source` au présent — à réécrire lors de la passe de doc d'ERGO-01.
