"""Retour LED SysEx sur contrôleur physique — encodage par famille de matériel.

Ce module ne sait qu'une chose : allumer le pad d'un widget dans une couleur. D'où vient la
couleur ne le regarde pas — elle arrive soit de `style.color` (la couleur configurée du
widget, qu'il pose à l'affichage d'une vue), soit du puits `extensions.led_set`, par lequel
un autre pack pousse une couleur qu'il a calculée (le pack DMX depuis ses projecteurs). Les
deux packs ne se connaissent pas (cf. DEC-81).

Les encodages SysEx par famille (Launchpad X/Mini/Mk2/Pro, APC mini mk2) et les throttles
durement acquis (BUG-018, BUG-020, BUG-026, BUG-027) sont repris tels quels de padloom v1.
"""

import logging
import time

import mido
from sqlmodel import Session, select

import live
from services import binding_queries
from models import Device, Widget
from packs.midi import transport as midi

_logger = logging.getLogger("led_feedback")

# SysEx pour entrer en "Programmer Mode" (nécessaire sur les Launchpad avant
# tout contrôle LED direct) — data sans F0/F7, mido les ajoute automatiquement.
_PROGRAMMER_MODE_SYSEX: dict[str, list[int]] = {
    "launchpad_x": [0x00, 0x20, 0x29, 0x02, 0x0C, 0x0E, 0x01],
    "launchpad_mini": [0x00, 0x20, 0x29, 0x02, 0x0D, 0x0E, 0x01],
    "launchpad_mk2": [0x00, 0x20, 0x29, 0x02, 0x18, 0x22, 0x00],
    "launchpad_pro": [0x00, 0x20, 0x29, 0x02, 0x1F, 0x21, 0x01],
}

_RGB_EXACT_LAUNCHPADS = {"launchpad_x": 0x0C, "launchpad_mini": 0x0D}

# Ports de sortie APC mini mk2 ayant déjà reçu le message "Introduction" — le
# protocole officiel dit qu'il doit être envoyé une fois "before any other
# device-specific message", pas avant chaque couleur : le renvoyer à chaque
# appel (comme pour le Programmer Mode Launchpad, supposé idempotent par
# analogie) a fait échouer silencieusement les mises à jour suivantes en
# conditions réelles (cf. .dev/BUGS.md BUG-018) — vraisemblablement un
# problème de cadence (4 messages SysEx en rafale au lieu de 2).
_apc_introduced_ports: set[str] = set()

# Ce qu'on a allumé sur chaque surface (port + famille), pour pouvoir l'ÉTEINDRE quand la vue
# suivante ne l'utilise pas. Sans cette mémoire, une touche sans widget dans la nouvelle vue
# gardait la couleur que lui avait donnée la précédente, et le contrôleur montrait un mélange des
# deux (BUG-057). On n'envoie que la différence : éteindre toute la surface à chaque changement de
# vue coûterait 84 messages sur un APC, ce que BUG-026/027/036 interdisent précisément.
_lit: dict[tuple[str, str | None], set[int]] = {}

# Délai entre deux envois consécutifs dans resync_view_leds — une vue comme
# "AKAI" a 64 widgets liés ; les envoyer en rafale absolue a démontré pouvoir
# faire planter la connexion MIDI réelle (cf. .dev/BUGS.md BUG-020), même
# logique que le throttle déjà appliqué au message "Introduction" (BUG-018).
_RESYNC_INTER_MESSAGE_SECONDS = 0.01

# Familles de matériel qui doivent être explicitement basculées en "Programmer
# Mode" pour que leurs note/CC correspondent au layout déclaratif (grille +
# boutons de contrôle, cf. .dev/DECISIONS.md DEC-30/DEC-31) — sinon le device
# reste dans son mode Live/Session par défaut, avec une toute autre numérotation.
# Exposé publiquement pour que `midi_dispatch.py` sache quand ré-appliquer ce
# mode à l'écoute (learn()) et à la reconnexion (cf. BUG-016).
PROGRAMMER_MODE_HARDWARE = frozenset(_PROGRAMMER_MODE_SYSEX)


def enter_programmer_mode(output_port: str, hardware_profile: str) -> None:
    """Envoie le SysEx de bascule en Programmer Mode. Idempotent côté device —
    peut être renvoyé à chaque (ré)écoute sans effet de bord, cf. `send_led`."""
    midi.send(output_port, mido.Message("sysex", data=_PROGRAMMER_MODE_SYSEX[hardware_profile]))


def forget_apc_introduction(output_port: str) -> None:
    """À appeler quand un APC mini mk2 vient de (ré)apparaître (écoute ou
    reconnexion, cf. BUG-016/BUG-018) : oublie que ce port de sortie a déjà
    reçu le message "Introduction" — un cycle d'alimentation USB (débranchement
    inclus) remet le firmware à zéro, il faudra donc le réenvoyer une fois
    avant la prochaine couleur (cf. `send_led`)."""
    _apc_introduced_ports.discard(output_port)
    for surface in [s for s in _lit if s[0] == output_port]:
        del _lit[surface]  # matériel réinitialisé : plus rien n'y est allumé de notre fait


def resolve_output_port(input_port_name: str, hardware_profile: str | None) -> str | None:
    """Trouve le port de sortie à utiliser pour la LED à partir du port
    d'entrée écouté. Cas particulier vérifié sur matériel réel (padloom,
    `_find_matching_output`) : l'APC mini mk2 expose 2 ports homonymes en
    entrée/sortie ("...Notes"/"...Control"), mais le contrôle LED ne répond
    QUE sur "...Control" — même quand on écoute les notes sur "...Notes"."""
    out_names = midi.list_ports()
    if hardware_profile == "apc_mini_mk2":
        return next((n for n in out_names if "control" in n.lower()), None)
    if input_port_name in out_names:
        return input_port_name
    for suffix_in, suffix_out in ((" Out", " In"), ("Out", "In")):
        if input_port_name.endswith(suffix_in):
            candidate = input_port_name[: -len(suffix_in)] + suffix_out
            if candidate in out_names:
                return candidate
    base = input_port_name.rsplit(" ", 1)[0]
    return next((n for n in out_names if n.startswith(base)), None)


def _palette_velocity(r: int, g: int, b: int) -> int:
    """Couleur RGB -> vélocité palette Launchpad classique (0-127), pour tout
    device sans encodage RGB exact connu (cf. `_hex_to_velocity` de padloom,
    adapté ici pour partir de RGB directement plutôt que d'un hex de widget).
    La palette n'a pas de niveau : la teinte se choisit sur la couleur ramenée à pleine force, sinon
    un rouge à 30 % ne passe aucun seuil et sort blanc (BUG-148)."""
    peak = max(r, g, b)
    if peak < 40:
        return 0
    r, g, b = (c * 255 // peak for c in (r, g, b))
    if r > 120 and g > 120 and b > 120 and max(r, g, b) - min(r, g, b) < 80:
        return 3
    palette = [
        (r > 150 and r > g * 2 and r > b * 2, 69),
        (g > 150 and g > r * 2 and g > b * 2, 17),
        (b > 150 and b > g * 1.5 and r <= max(g, 80), 41),
        (g > 120 and b > 120 and r < min(g, b) * 0.5, 29),
        (r > 150 and g > 150 and b < min(r, g) * 0.5, 90),
        (r > 150 and b > 150 and g < min(r, b) * 0.5, 57),
        (b > 100 and r > 80 and b > g and r > g * 1.5, 49),
        (r > 180 and 60 < g < 180 and b < 80, 84),
        (g > 150 and r > 80 and b < 80, 9),
    ]
    for condition, velocity in palette:
        if condition:
            return velocity
    return 3


def _apc_introduction_sysex() -> list[int]:
    """Message "Introduction" — le protocole officiel Akai (APC mini mk2
    Communication Protocol v1.0, p.13) dit explicitement qu'il doit être envoyé
    "before any other device-specific message" pour que le firmware initialise
    la session de contrôle. Jamais implémenté jusqu'ici (repris de padloom v1
    par DEC-11 sans ce handshake) — cause probable du retour LED qui n'a
    jamais été confirmé visuellement (DEC-11) : le SysEx couleur est bien
    envoyé sans erreur, mais le firmware ne l'applique pas tant qu'aucune
    Introduction n'a été reçue. Version arbitraire (1.0.0), le firmware ne
    semble s'en servir que pour son propre suivi de compatibilité."""
    return [0x47, 0x7F, 0x4F, 0x60, 0x00, 0x04, 0x00, 0x01, 0x00, 0x00]


def _apc_rgb_sysex(note: int, r: int, g: int, b: int) -> list[int]:
    """SysEx couleur RGB exacte APC mini mk2 (grille 0x00-0x3F uniquement) —
    format F0 47 7F 4F 24 <lenMSB> <lenLSB> startPad endPad R_MSB R_LSB G_MSB
    G_LSB B_MSB B_LSB F7, chaque composante 8 bits coupée en 1 bit de poids
    fort + 7 bits de poids faible. Source : AKAI APC mini mk2 Communication
    Protocol v1.0 (non re-vérifié indépendamment, repris tel quel de padloom)."""
    return [
        0x47, 0x7F, 0x4F, 0x24, 0x00, 0x08,
        note, note,
        (r >> 7) & 0x01, r & 0x7F,
        (g >> 7) & 0x01, g & 0x7F,
        (b >> 7) & 0x01, b & 0x7F,
    ]


def _apc_rgb_bulk_sysex(entries: list[tuple[int, int, int, int]]) -> list[int]:
    """Même format que `_apc_rgb_sysex`, mais avec le bloc `startPad endPad
    R G B` (8 octets) répété une fois par entrée dans le MÊME message SysEx —
    le protocole officiel le prévoit explicitement ("Repeat bytes 8-15 for
    each additional pad color change"). Permet de rafraîchir toute la grille
    en un seul envoi au lieu d'un message par pad — cf. .dev/BUGS.md BUG-026
    (chargement visiblement pad par pad, lent, signalé par François)."""
    body: list[int] = []
    for note, r, g, b in entries:
        body += [note, note, (r >> 7) & 0x01, r & 0x7F, (g >> 7) & 0x01, g & 0x7F, (b >> 7) & 0x01, b & 0x7F]
    length = len(body)
    return [0x47, 0x7F, 0x4F, 0x24, (length >> 7) & 0x7F, length & 0x7F, *body]


def _launchpad_rgb_bulk_sysex(device_id: int, entries: list[tuple[int, int, int, int]]) -> list[int]:
    """SysEx Launchpad X/Mini "Set LED": une spec `03 index R G B` (RGB, 0-127) par LED,
    plusieurs dans le même message — évite un envoi par pad (cf. BUG-026 pour l'APC)."""
    body: list[int] = []
    for index, r, g, b in entries:
        body += [0x03, index, r >> 1, g >> 1, b >> 1]
    return [0x00, 0x20, 0x29, 0x02, device_id, 0x03, *body]


def _led_index(binding: dict, hardware_profile: str | None) -> int | None:
    """Index LED d'une liaison. Sur Launchpad, la rangée du haut (91-98) envoie des
    control_change et non des notes, mais s'allume par le même index (BUG-036)."""
    if binding.get("message") == "note":
        return binding.get("note")
    if binding.get("message") == "control_change" and hardware_profile in _RGB_EXACT_LAUNCHPADS:
        return binding.get("controller")
    return None


_APC_SINGLE_LED_RANGE = range(0x64, 0x78)  # Track (0x64-0x6B, LED rouge fixe) + Scene (0x70-0x77, LED verte fixe)

# Nombre max de pads par SysEx "bulk" (BUG-027) : un seul message pour les 64
# pads de la vue AKAI n'en mettait à jour que la moitié en conditions réelles
# (visible : seule la moitié haute de la grille changeait) — signe probable
# d'un buffer SysEx limité côté firmware qui tronque silencieusement le
# message plutôt que de lever une erreur. 16 pads/message (128 octets de
# données) reste largement sous les tailles de buffer USB-MIDI habituelles,
# tout en gardant l'essentiel du gain de vitesse de BUG-026 (4 messages pour
# 64 pads au lieu de 64, au lieu d'un seul qui se fait tronquer).
_APC_BULK_CHUNK_SIZE = 16


# Une couleur « éteinte » pour une LED qui ne sait qu'allumer ou éteindre (Track/Scene de l'APC).
#
# Le champ `color` d'un widget sert À LA FOIS d'apparence à l'écran et de retour LED. Exiger le
# noir exact pour éteindre obligeait à poser un pad #000000, donc invisible à l'écran — alors que
# l'écran est justement ce qu'on regarde pour vérifier qu'on appuie au bon endroit. Un seuil règle
# les deux : une couleur assez sombre éteint la LED tout en restant lisible sur fond sombre.
#
# 25 % de luminance perçue : plus sombre que #404040 environ. #1a1a1a est éteint, un gris moyen
# (#6b7280) et toutes les couleurs vives restent allumés.
_DARK_THRESHOLD = 0.25


def _is_dark(r: int, g: int, b: int) -> bool:
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 < _DARK_THRESHOLD


def send_led(output_port: str, hardware_profile: str | None, note: int, r: int, g: int, b: int) -> None:
    """Envoie une couleur (0-255 par canal) sur une LED. Launchpad X/Mini :
    SysEx RGB exact (palette-free, nécessite le Programmer Mode). APC mini
    mk2 : SysEx RGB exact sur la grille (0x00-0x3F) ; boutons Track/Scene
    (0x64-0x77) en "Single LED" — pas de RGB possible, juste allumé/éteint
    dans une couleur FIXÉE PAR LE MATÉRIEL (rouge pour Track, vert pour
    Scene, cf. protocole officiel Akai) : on choisit seulement si c'est
    "quelque chose" (allumé) ou "rien" (éteint, r=g=b=0), jamais la teinte.
    Shift (0x7A) et les autres boutons hors grille n'ont AUCUNE LED
    (protocole : "LED: None") — rien à envoyer, silencieusement ignoré.
    Autres appareils (dont Launchpad Mk2/Pro, faute d'implémentation dédiée
    dans padloom lui-même) : palette approximative via note_on — pas une
    vraie couleur RGB."""
    if hardware_profile in _RGB_EXACT_LAUNCHPADS:
        device_id = _RGB_EXACT_LAUNCHPADS[hardware_profile]
        # ponytail : renvoyer le Programmer Mode à chaque appel plutôt qu'une seule fois —
        # idempotent côté Launchpad, plus simple que de suivre un état "déjà basculé".
        # Depuis BUG-016/DEC-31, `midi_dispatch` le renvoie aussi à l'écoute/reconnexion —
        # ce renvoi-ci reste un filet de sécurité pour la LED spécifiquement.
        enter_programmer_mode(output_port, hardware_profile)
        midi.send(
            output_port,
            mido.Message("sysex", data=[0x00, 0x20, 0x29, 0x02, device_id, 0x03, 0x03, note, r >> 1, g >> 1, b >> 1]),
        )
    elif hardware_profile == "apc_mini_mk2":
        if 0x00 <= note <= 0x3F:
            if output_port not in _apc_introduced_ports:
                midi.send(output_port, mido.Message("sysex", data=_apc_introduction_sysex()))
                _apc_introduced_ports.add(output_port)
            midi.send(output_port, mido.Message("sysex", data=_apc_rgb_sysex(note, r, g, b)))
        elif note in _APC_SINGLE_LED_RANGE:
            midi.send(output_port, mido.Message("note_on", note=note, velocity=0 if _is_dark(r, g, b) else 1, channel=0))
        # Shift (0x7A) et le reste : aucune LED sur cet appareil, rien à envoyer.
    else:
        midi.send(output_port, mido.Message("note_on", note=note, velocity=_palette_velocity(r, g, b)))


def _hex_to_rgb(hexcolor: str) -> tuple[int, int, int] | None:
    hexcolor = hexcolor.lstrip("#")
    if len(hexcolor) != 6:
        return None
    try:
        return tuple(int(hexcolor[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return None


def resync_view_leds(session: Session, view_id: int) -> None:
    """Repousse la couleur de chaque widget lié (liaison MIDI de type "note")
    d'une Vue vers son contrôleur physique — appelée quand un Player déclare
    afficher cette Vue (`{"type": "hello", ...}`, cf. `routers/live.py`).

    Retirée une première fois de ce point d'accroche (BUG-020) après un gel
    serveur reproduit 2 fois en conditions réelles ; la cause s'est avérée
    être un bug totalement indépendant (BUG-021, singleton `sounddevice.play()`
    incompatible avec des lectures audio superposées) — corrigé depuis, et le
    branchement ici est passé par `asyncio.to_thread` (cf. `routers/live.py`)
    pour ne jamais bloquer la boucle asyncio, même si un envoi MIDI réel
    s'avérait lent (même classe de précaution que BUG-008).

    Sans un appel explicite comme celui-ci, une LED physique ne reflète l'état
    voulu que par accident : elle n'est mise à jour QUE par un `dmx_output`
    réellement exécuté (`on_dmx_written`, event-driven) — jamais à l'ouverture
    du Player, jamais au démarrage du serveur. Un widget purement décoratif
    (couleur fixe via `style.color`, pas une vraie fixture qui varie en direct
    — cf. la vue "AKAI") ne déclenche justement JAMAIS de `dmx_output`, donc sa
    LED ne reçoit plus jamais rien après la première fois — jusqu'à un
    incident (BUG-019) ou un simple redémarrage.

    Couleur par widget : `style.color`, sa couleur configurée — une donnée générique, que ce
    pack peut lire sans rien savoir d'un domaine. Une couleur qui VARIE en direct (celle d'un
    projecteur piloté) n'arrive pas par ici : le pack qui la calcule la pousse par
    `extensions.led_set`, dont ce module est le puits (cf. DEC-81). Les deux chemins se
    rejoignent dans `set_widget_color`, et aucun des deux packs n'importe l'autre.

    La grille RGB d'un APC mini mk2 (0x00-0x3F) est regroupée par port de
    sortie et envoyée en **un seul** SysEx (`_apc_rgb_bulk_sysex`, le
    protocole officiel le permet explicitement) plutôt qu'un message par pad
    — un message par pad se voyait à l'écran (pads qui s'allument un par un,
    perceptiblement lent), cf. .dev/BUGS.md BUG-026. Les boutons Track/Scene
    (Single LED, jamais nombreux) restent envoyés un par un.

    Best-effort : ne doit jamais faire planter la connexion WebSocket du
    Player, cf. `routers/live.py`."""
    apc_grid_batches: dict[str, list[tuple[int, int, int, int]]] = {}
    launchpad_batches: dict[tuple[str, str], list[tuple[int, int, int, int]]] = {}
    wanted: dict[tuple[str, str | None], set[int]] = {}
    for widget, binding in binding_queries.of_kind(session, "midi", [view_id]):
        device = session.get(Device, binding["device_id"])
        if device is None or device.kind != "midi":
            continue
        port_name = device.config.get("port_name")
        if not port_name:
            continue
        hardware_profile = device.config.get("hardware_profile")
        note = _led_index(binding, hardware_profile)
        if note is None:
            continue
        output_port = resolve_output_port(port_name, hardware_profile)
        if not output_port:
            continue

        color = _hex_to_rgb(widget.style.get("color", ""))
        # Retenu même sans couleur : la touche appartient à cette vue, donc rien à y éteindre.
        wanted.setdefault((output_port, hardware_profile), set()).add(note)
        if color is None:
            continue

        if hardware_profile in _RGB_EXACT_LAUNCHPADS:
            launchpad_batches.setdefault((output_port, hardware_profile), []).append((note, *color))
            continue
        if hardware_profile == "apc_mini_mk2" and 0x00 <= note <= 0x3F:
            if output_port not in _apc_introduced_ports:
                try:
                    midi.send(output_port, mido.Message("sysex", data=_apc_introduction_sysex()))
                    _apc_introduced_ports.add(output_port)
                except Exception:
                    _logger.warning("Introduction APC échouée (port=%s)", output_port, exc_info=True)
            apc_grid_batches.setdefault(output_port, []).append((note, *color))
            continue

        try:
            send_led(output_port, hardware_profile, note, *color)
        except Exception:
            _logger.warning("Resync LED échoué (widget=%s, note=%s)", widget.id, note, exc_info=True)
        time.sleep(_RESYNC_INTER_MESSAGE_SECONDS)  # cf. BUG-018/BUG-020 : jamais de rafale SysEx

    # Éteindre ce que la vue d'avant avait allumé et que celle-ci n'utilise pas (BUG-057).
    for surface, notes in list(_lit.items()):
        output_port, hardware_profile = surface
        for note in sorted(notes - wanted.get(surface, set())):
            if hardware_profile in _RGB_EXACT_LAUNCHPADS:
                launchpad_batches.setdefault(surface, []).append((note, 0, 0, 0))
            elif hardware_profile == "apc_mini_mk2" and 0x00 <= note <= 0x3F:
                apc_grid_batches.setdefault(output_port, []).append((note, 0, 0, 0))
            else:
                try:
                    send_led(output_port, hardware_profile, note, 0, 0, 0)
                except Exception:
                    _logger.warning("Extinction LED échouée (note=%s)", note, exc_info=True)
                time.sleep(_RESYNC_INTER_MESSAGE_SECONDS)
    for surface, notes in wanted.items():
        _lit[surface] = set(notes)

    _flush_led_batches(apc_grid_batches, launchpad_batches)


def _flush_led_batches(
    apc_grid_batches: dict[str, list[tuple[int, int, int, int]]],
    launchpad_batches: dict[tuple[str, str], list[tuple[int, int, int, int]]],
) -> None:
    """Envoie les lots de couleurs accumulés par `resync_view_leds` — un seul SysEx par lot de
    `_APC_BULK_CHUNK_SIZE` pads maximum (cf. BUG-027), jamais en rafale absolue (cf. BUG-018/BUG-020)."""
    for (output_port, hardware_profile), entries in launchpad_batches.items():
        try:
            enter_programmer_mode(output_port, hardware_profile)
        except Exception:
            _logger.warning("Programmer Mode échoué (port=%s)", output_port, exc_info=True)
        for i in range(0, len(entries), _APC_BULK_CHUNK_SIZE):
            chunk = entries[i : i + _APC_BULK_CHUNK_SIZE]
            data = _launchpad_rgb_bulk_sysex(_RGB_EXACT_LAUNCHPADS[hardware_profile], chunk)
            try:
                midi.send(output_port, mido.Message("sysex", data=data))
            except Exception:
                _logger.warning("Resync LED en masse échoué (port=%s)", output_port, exc_info=True)
            time.sleep(_RESYNC_INTER_MESSAGE_SECONDS)

    for output_port, entries in apc_grid_batches.items():
        for i in range(0, len(entries), _APC_BULK_CHUNK_SIZE):
            chunk = entries[i : i + _APC_BULK_CHUNK_SIZE]
            try:
                midi.send(output_port, mido.Message("sysex", data=_apc_rgb_bulk_sysex(chunk)))
            except Exception:
                _logger.warning(
                    "Resync LED en masse échoué (port=%s, %d pads)", output_port, len(chunk), exc_info=True
                )
            time.sleep(_RESYNC_INTER_MESSAGE_SECONDS)


def set_widget_color(session: Session, widget_id: int, rgb: tuple[int, int, int]) -> None:
    """Allume le retour physique d'un widget — le puits enregistré auprès du noyau.

    Appelé par `extensions.led_set`, donc par n'importe quel pack qui sait calculer une
    couleur pour un widget, sans jamais importer celui-ci. Résout le déclencheur `midi` du
    widget, son port de sortie et l'encodage propre à la famille de matériel.

    Best-effort et silencieux : un contrôleur débranché ne doit jamais faire échouer l'envoi
    qui a produit cette couleur (un `dmx_output`, par exemple)."""
    target = _target_of(session, widget_id)
    if target is None:
        return
    output_port, hardware_profile, index = target
    try:
        send_led(output_port, hardware_profile, index, *rgb)
    except Exception:
        _logger.warning("Retour LED échoué (widget=%s)", widget_id, exc_info=True)


def _target_of(session: Session, widget_id: int) -> tuple[str, str | None, int] | None:
    """(port de sortie, famille de matériel, index LED) du widget, ou None s'il n'a rien à
    allumer — pas de déclencheur MIDI, périphérique disparu, touche sans LED, ou une vue qu'aucun
    Player n'affiche : la surface montre la vue ouverte, et la même touche peut y servir à autre
    chose (BUG-147). Aucun Player ouvert : repli permissif (cf. `live.active_view_ids`)."""
    active = live.active_view_ids()
    if active:
        widget = session.get(Widget, widget_id)
        if widget is None or widget.view_id not in active:
            return None
    binding = binding_queries.first_of_kind(session, widget_id, "midi")
    if not binding or binding.get("message") not in ("note", "control_change"):
        return None
    device = session.get(Device, binding.get("device_id"))
    if device is None or device.kind != "midi":
        return None
    port_name = device.config.get("port_name")
    if not port_name:
        return None
    hardware_profile = device.config.get("hardware_profile")
    output_port = resolve_output_port(port_name, hardware_profile)
    index = _led_index(binding, hardware_profile)
    if not output_port or index is None:
        return None
    return output_port, hardware_profile, index


def set_widget_colors(session: Session, entries: list[tuple[int, tuple[int, int, int]]]) -> None:
    """Allume le retour physique de plusieurs widgets d'un coup — le puits en masse enregistré
    auprès du noyau (`extensions.led_set_many`).

    Existe parce qu'un pack qui ANIME des pads (un spectre sonore) en repeint des dizaines par
    image : un `set_widget_color` par pad, c'est un SysEx par pad, et un contrôleur réel décroche
    ou tronque (BUG-018, BUG-020, BUG-026, BUG-027). Ici tout ce qui vise la même surface part
    dans le même message, par paquets de `_APC_BULK_CHUNK_SIZE` — exactement la mécanique que
    `resync_view_leds` utilise déjà au changement de vue.

    Best-effort et silencieux, comme `set_widget_color`.

    ponytail : une requête de liaison par widget (`_target_of`). 64 pads à 4 images/seconde, ça
    fait ~256 petites lectures SQLite par seconde — invisible ici. Si un jour ça pèse, la voie
    est un cache port/index par widget, invalidé quand une liaison change."""
    apc_grid_batches: dict[str, list[tuple[int, int, int, int]]] = {}
    launchpad_batches: dict[tuple[str, str], list[tuple[int, int, int, int]]] = {}
    for widget_id, rgb in entries:
        target = _target_of(session, widget_id)
        if target is None:
            continue
        output_port, hardware_profile, index = target
        if hardware_profile in _RGB_EXACT_LAUNCHPADS:
            launchpad_batches.setdefault((output_port, hardware_profile), []).append((index, *rgb))
        elif hardware_profile == "apc_mini_mk2" and 0x00 <= index <= 0x3F:
            if output_port not in _apc_introduced_ports:
                try:
                    midi.send(output_port, mido.Message("sysex", data=_apc_introduction_sysex()))
                    _apc_introduced_ports.add(output_port)
                except Exception:
                    _logger.warning("Introduction APC échouée (port=%s)", output_port, exc_info=True)
            apc_grid_batches.setdefault(output_port, []).append((index, *rgb))
        else:
            # Track/Scene, palette approchée… : jamais nombreux, et sans format groupé.
            try:
                send_led(output_port, hardware_profile, index, *rgb)
            except Exception:
                _logger.warning("Retour LED échoué (widget=%s)", widget_id, exc_info=True)
            time.sleep(_RESYNC_INTER_MESSAGE_SECONDS)  # cf. BUG-018/BUG-020 : jamais de rafale
    _flush_led_batches(apc_grid_batches, launchpad_batches)
