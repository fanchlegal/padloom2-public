"""Dispatch des messages MIDI entrants vers les Widgets liés ("MIDI Learn").

Cf. CAHIER_DES_CHARGES.md §6.7 et .dev/DECISIONS.md DEC-07. Le retour LED
(`feedback_source`, encodage SysEx par famille de matériel) n'est PAS
implémenté ici — seule l'association bouton physique -> widget et son
déclenchement le sont, cf. .dev/TASKS.md PHASE2TER-02 pour la suite.

La liaison vit sur le Widget (pas de position implicite) : {device_id,
message: "note"|"control_change", note|controller, channel}. Elle n'est
résolue que parmi les widgets des Vues actuellement affichées dans un Player
(`live.active_view_ids()`, cf. BUG-013) — sinon, repli permissif sur tous les
widgets si aucun Player n'est connecté, pour ne pas bloquer un déclenchement
de test via l'API seule.
"""

import asyncio
import logging
import threading
import time
import traceback

import mido
from sqlmodel import Session, select

from packs.midi import led as led_feedback
import live
from blocks import run_flow
from db import engine as _default_engine
from services import binding_queries
from models import Device, Widget
from packs.midi import transport as midi

_logger = logging.getLogger("midi_dispatch")
_loop: asyncio.AbstractEventLoop | None = None
_engine = _default_engine
_learn_waiters: dict[str, asyncio.Future] = {}

# Échantillonnage des control_change (fader/knob) — un geste rapide sur un
# fader physique peut envoyer des dizaines de CC par seconde, chacun ouvrant
# sa propre session DB synchrone (bloquante pour la boucle asyncio, cf.
# .dev/BUGS.md BUG-008) dans `_handle`. Même seuil que le throttle déjà en
# place côté client pour les mêmes contrôles (cf. PLAYER-03, 30ms). Clé =
# (port, controller, channel) pour ne pas mélanger deux faders différents.
_CC_THROTTLE_SECONDS = 0.03
_last_cc_dispatch: dict[tuple[str, int, int], float] = {}

# BUG-028 : l'échantillonnage ci-dessus ne fait que retenir le PREMIER message
# d'une rafale et jeter tout le reste — si le DERNIER message d'un geste rapide
# (ex. fader lâché en position 0) tombe dans la fenêtre de throttle, il était
# purement et simplement perdu : le widget à l'écran restait bloqué sur une
# valeur intermédiaire, jamais la position réelle d'arrivée. `_last_cc_message`
# retient toujours le DERNIER message vu (même throttlé) ; un `threading.Timer`
# programme son envoi de rattrapage si rien de plus récent n'arrive avant la
# fin de la fenêtre — un simple debounce à la fin de la rafale.
_last_cc_message: dict[tuple[str, int, int], mido.Message] = {}
_pending_cc_flush: dict[tuple[str, int, int], threading.Timer] = {}

# BUG-029 : dernière valeur normalisée (0..1) vue pour chaque control_change
# physique, clé (device_id, controller, channel) — pas par widget, pour que
# toute vue partageant la même liaison en profite. Alimenté par `_handle` à
# chaque mouvement réel ; permet à `resync_fader_values` de renvoyer aux
# Players qui s'ouvrent ensuite la vraie position sans attendre un nouveau
# geste sur le fader. Ne connaît rien tant qu'aucun mouvement n'a eu lieu
# depuis le démarrage du serveur (pas de requête d'état au device lui-même).
_last_known_cc_value: dict[tuple[int, int, int], float] = {}

# Où est chaque fader ou bouton rotatif, clé (port, controller, channel), qu'il ait servi à un widget
# ou non. Donné au flow (`ctx["previous_v"]`) : un bloc peut y voir qu'un fader a bougé ailleurs.
_positions: dict[tuple[str, int, int], float] = {}


def configure(loop: asyncio.AbstractEventLoop, engine=None) -> None:
    """`engine` par défaut = la vraie base (`db.engine`) ; surchargeable pour les
    tests, qui utilisent chacun une base SQLite en mémoire isolée."""
    global _loop, _engine
    _loop = loop
    if engine is not None:
        _engine = engine


def _is_press(message: mido.Message) -> bool:
    """"Signal à traiter" pour `_handle` : un vrai press de note, ou N'IMPORTE
    QUELLE valeur de control_change — y compris 0. Un fader/knob physique
    descendu à fond envoie légitimement value=0 : ce n'est pas un
    "relâchement" comme un note_off, c'est sa position réelle. Avant ce
    correctif, value=0 était traité comme un relâchement et purement ignoré —
    un fader tiré rapidement à fond ne s'affichait jamais à 0 à l'écran
    (cf. .dev/BUGS.md BUG-028)."""
    if message.type == "note_on":
        return message.velocity > 0
    return message.type == "control_change"


def _signature(message: mido.Message) -> dict:
    # note_off compris : un relâchement décrit le MÊME bouton que l'appui qui l'a précédé, donc la
    # même signature — c'est ce qui permet au widget de porter ses deux déclencheurs sur un bouton.
    if message.type in ("note_on", "note_off"):
        return {"message": "note", "note": message.note, "channel": message.channel}
    return {"message": "control_change", "controller": message.control, "channel": message.channel}


def _matches(binding: dict, device_ids: set[int], signature: dict) -> bool:
    """`device_ids` : TOUS les Devices (potentiellement plusieurs projets, cf. BUG-041) qui
    partagent le port physique d'où vient ce message — pas UN Device précis."""
    if binding.get("device_id") not in device_ids or binding.get("message") != signature["message"]:
        return False
    if binding.get("channel") != signature["channel"]:
        return False
    if signature["message"] == "note":
        return binding.get("note") == signature["note"]
    return binding.get("controller") == signature["controller"]


def _find_device_by_port(session: Session, port_name: str) -> Device | None:
    """Un seul Device "représentatif" pour ce port — sert à lire une config qui ne dépend pas du
    projet (ex. `hardware_profile`, forcément identique pour tous les Devices d'un même contrôleur
    physique). Ne PAS s'en servir pour résoudre quel widget déclencher (cf. `_find_devices_by_port`,
    BUG-041) : peu importe LEQUEL de ces Devices est renvoyé pour ça, seul son `config` compte ici."""
    devices = session.exec(select(Device).where(Device.kind == "midi")).all()
    return next((d for d in devices if d.config.get("port_name") == port_name), None)


def _find_devices_by_port(session: Session, port_name: str) -> list[Device]:
    """TOUS les Devices `kind=midi` qui partagent ce `port_name`, tous projets confondus — un même
    contrôleur physique peut être réutilisé (donc représenté par plusieurs Devices) sur plusieurs
    projets de cette machine, cf. .dev/BUGS.md BUG-041."""
    devices = session.exec(select(Device).where(Device.kind == "midi")).all()
    return [d for d in devices if d.config.get("port_name") == port_name]


_HANDLED_MESSAGE_TYPES = {"note_on", "note_off", "control_change"}


def _dispatch(port_name: str, message: mido.Message) -> None:
    future = asyncio.run_coroutine_threadsafe(_handle(port_name, message), _loop)
    # `run_coroutine_threadsafe` avale silencieusement toute exception tant que
    # personne ne consulte le Future — jamais le cas ici (fire-and-forget depuis
    # le thread rtmidi) sans ce callback, donc un flow qui plante côté MIDI
    # physique ne laissait absolument aucune trace (ni crash ni log).
    future.add_done_callback(_log_dispatch_error)


def _flush_cc(port_name: str, key: tuple[str, int, int]) -> None:
    """Rappelé par le `threading.Timer` programmé dans `_on_message` quand un
    message control_change a été throttlé : si rien de plus récent n'est
    arrivé entre-temps pour ce même contrôle, on envoie quand même la
    DERNIÈRE valeur vue plutôt que de la perdre — cf. BUG-028."""
    _pending_cc_flush.pop(key, None)
    message = _last_cc_message.get(key)
    if message is None or _loop is None:
        return
    _last_cc_dispatch[key] = time.monotonic()
    _dispatch(port_name, message)


def _on_message(port_name: str, message: mido.Message) -> None:
    """Callback rtmidi (thread séparé de la lib, pas l'event loop) — rebascule
    immédiatement sur l'event loop asyncio avant de toucher DB/état partagé.

    Filtre les messages temps réel (clock, active sensing...) ICI, avant de
    traverser le thread — certains contrôleurs (dont l'APC mini mk2) en
    envoient en continu, et chacun coûte un aller-retour thread→event loop
    pour rien. Les control_change sont en plus échantillonnés (cf.
    `_last_cc_dispatch` ci-dessus) — cause confirmée d'un blocage total du
    serveur, cf. .dev/BUGS.md BUG-008 ; la dernière valeur d'une rafale
    throttlée est rattrapée par un timer de fin de fenêtre, cf. BUG-028."""
    if _loop is None or message.type not in _HANDLED_MESSAGE_TYPES:
        return
    if message.type == "control_change":
        key = (port_name, message.control, message.channel)
        _last_cc_message[key] = message
        now = time.monotonic()
        if now - _last_cc_dispatch.get(key, 0.0) < _CC_THROTTLE_SECONDS:
            # throttlé : (re)programme un rattrapage avec CETTE valeur, au cas
            # où rien de plus récent n'arrive avant la fin de la fenêtre (ex.
            # l'utilisateur relâche le fader pile à ce moment-là).
            existing = _pending_cc_flush.get(key)
            if existing is not None:
                existing.cancel()
            timer = threading.Timer(_CC_THROTTLE_SECONDS, _flush_cc, args=(port_name, key))
            timer.daemon = True
            _pending_cc_flush[key] = timer
            timer.start()
            return
        existing = _pending_cc_flush.pop(key, None)
        if existing is not None:
            existing.cancel()
        _last_cc_dispatch[key] = now
    _dispatch(port_name, message)


def _log_dispatch_error(future: "asyncio.Future") -> None:
    exc = future.exception()
    if exc is not None:
        _logger.error("Erreur dans le dispatch MIDI physique:\n%s", "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        ))


async def _handle(port_name: str, message: mido.Message) -> None:
    is_press = _is_press(message)

    waiter = _learn_waiters.get(port_name)
    if waiter is not None and not waiter.done():
        if is_press:
            waiter.set_result(message)
        return  # apprentissage en cours : jamais de dispatch normal en parallèle

    # Un relâchement ne déclenche pas les mêmes widgets qu'un appui : il est cherché parmi les
    # déclencheurs de sorte « midi_release », que porte un pad de flash (appui = à fond,
    # relâchement = on rend la lumière d'avant). Un widget ordinaire n'en porte pas, donc lever le
    # doigt ne fait toujours rien — c'est le comportement d'avant, devenu un cas particulier.
    binding_kind = "midi" if is_press else "midi_release"

    signature = _signature(message)
    # Relâchement : `v = 0`, quelle que soit la vélocité de note_off qu'envoie le contrôleur.
    # C'est ce qui fait qu'un simple bloc `condition` et son expression par défaut `v > 0` sépare
    # l'appui du relâchement dans le flow, sans brique dédiée.
    velocity = (message.velocity if message.type == "note_on" else message.value) if is_press else 0
    normalized = velocity / 127

    extra = {}
    if message.type == "control_change":
        # Noté avant tout abandon et avant tout `await` : un mouvement qui ne sert à rien compte aussi.
        position = (port_name, message.control, message.channel)
        extra = {"previous_v": _positions.get(position)}
        _positions[position] = normalized

    with Session(_engine) as session:
        # Tous les Devices qui partagent ce port physique (potentiellement plusieurs projets sur
        # cette machine, cf. .dev/BUGS.md BUG-041) — jamais UN SEUL Device résolu arbitrairement :
        # un widget peut porter le `device_id` de n'importe lequel d'entre eux.
        device_ids = {d.id for d in _find_devices_by_port(session, port_name)}
        if not device_ids:
            return

        # Scope la résolution aux Vues réellement affichées dans un Player en ce
        # moment (cf. live.py::active_view_ids, déclaré par le Player lui-même à
        # l'ouverture de sa connexion WS) — pas à un contrôleur en particulier,
        # pour qu'un même contrôleur physique retrouve la bonne Vue quelle que
        # soit la façon dont elle a été ouverte (lien direct, plusieurs écrans
        # simultanés...), et pour qu'une Vue qui n'est affichée nulle part ne
        # puisse jamais "gagner" par accident une liaison physique partagée
        # avec la Vue réellement à l'écran (cf. .dev/BUGS.md BUG-013). Repli
        # permissif sur toutes les Vues si aucun Player n'est connecté du tout
        # (ex. test via l'API sans écran ouvert).
        active_view_ids = live.active_view_ids()

        bound = binding_queries.of_kind(session, binding_kind, active_view_ids or None)
        found = next(((w, c) for w, c in bound if _matches(c, device_ids, signature)), None)
        if found is None:
            return
        widget, binding = found
        if widget.block_flow is None:
            return
        resolved_device_id = binding["device_id"]  # le SIEN, pas un Device arbitraire du port

        context = {
            "v": normalized,
            **extra,
            "widget_id": widget.id,
            "view_id": widget.view_id,
            "project_id": widget.view.project_id if widget.view else None,
            # cf. routers/block_flows.py::trigger_widget pour "http" — même champ,
            # même bloc `route_by_trigger_source` côté flow.
            "trigger_source": binding_kind,
        }
        # Diffusé AVANT le flow, comme routers/block_flows.py::trigger_widget : le flash suit l'appui,
        # pas la fin d'un flow long (pad de banque audio).
        widget_id = widget.id
        await live.broadcast({"type": "widget_triggered", "widget_id": widget_id})
        log = await run_flow(widget.block_flow.graph_data, context, session)

    if signature["message"] == "control_change":
        # Un fader/knob physique bougé doit se refléter sur le widget continu
        # correspondant à l'écran — sinon l'appui fonctionne mais l'affichage
        # ne suit jamais la position réelle du contrôle (signalé par François).
        # Sauf si un bloc n'a pas suivi le geste : il dit alors où en est resté le widget (`shown_v`).
        shown = log.context.get("shown_v", normalized)
        await live.broadcast({"type": "widget_value", "widget_id": widget_id, "v": shown})
        # Retenue pour qu'un Player qui s'ouvre APRÈS ce mouvement (ou qui
        # recharge la page) retrouve la vraie position sans attendre un
        # nouveau geste sur le fader — cf. `resync_fader_values`/BUG-029.
        # Clé = (device_id, controller, channel), pas le widget : plusieurs
        # widgets (vues différentes) peuvent partager la même liaison
        # physique et doivent tous en profiter.
        _last_known_cc_value[(resolved_device_id, message.control, signature["channel"])] = normalized


async def resync_fader_values(session: Session, view_id: int) -> None:
    """Renvoie au Player qui vient de déclarer cette Vue (`{"type": "hello",
    ...}`) la dernière position connue de chaque widget lié par control_change
    — sans ça, un fader physique déjà bougé avant l'ouverture (ou avant un
    rechargement de page) affichait toujours sa valeur par défaut tant qu'on
    ne le touchait pas à nouveau (cf. .dev/BUGS.md BUG-029). Ne fait rien pour
    un contrôle jamais bougé depuis le démarrage du serveur — aucune requête
    d'état n'est faite au device lui-même, seulement ce qui a déjà été vu.
    Best-effort, ne doit jamais faire échouer la connexion WebSocket du
    Player (appelant, cf. `routers/live.py`) : ne fait ni I/O MIDI ni réseau
    bloquant, pas besoin de `to_thread` ici (contrairement à
    `led_feedback.resync_view_leds`)."""
    for widget, binding in binding_queries.of_kind(session, "midi", [view_id]):
        if binding.get("message") != "control_change":
            continue
        key = (binding.get("device_id"), binding.get("controller"), binding.get("channel"))
        value = _last_known_cc_value.get(key)
        if value is not None:
            await live.broadcast({"type": "widget_value", "widget_id": widget.id, "v": value})


def _reinitialize_hardware(port_name: str) -> None:
    """Rappelé par `outputs.midi` juste après chaque (ré)ouverture réelle du port
    d'entrée `port_name` (première écoute, et toute réouverture après un
    débranchement/rebranchement, cf. BUG-016) — un cycle d'alimentation USB
    remet la plupart des contrôleurs dans leur état par défaut, ce qui casse
    silencieusement soit le déclenchement soit le retour LED tant que rien ne
    les réinitialise :
    - **Launchpad** (`led_feedback.PROGRAMMER_MODE_HARDWARE`) : retombe en mode
      Live par défaut, où ses note/CC ne correspondent plus au layout
      déclaratif des gabarits (cf. .dev/DECISIONS.md DEC-30/DEC-31) — sans ce
      renvoi automatique du SysEx "Programmer Mode", l'opérateur devrait
      basculer le mode à la main à chaque fois. Repris du comportement de
      padloom v1 (connexion persistante, mode posé une fois pour toutes).
    - **APC mini mk2** : le firmware oublie avoir reçu le message
      "Introduction" (cf. BUG-018) — sans ça, le prochain retour LED serait
      silencieusement ignoré (protocole : "sent before any other
      device-specific message")."""
    # Un fader a pu bouger pendant que l'appareil était débranché : sa position n'est plus connue.
    for position in [p for p in list(_positions) if p[0] == port_name]:
        _positions.pop(position, None)
    with Session(_engine) as session:
        device = _find_device_by_port(session, port_name)
        if device is None:
            return
        hardware_profile = device.config.get("hardware_profile")
        output_port = led_feedback.resolve_output_port(port_name, hardware_profile)
        if not output_port:
            return
        try:
            if hardware_profile in led_feedback.PROGRAMMER_MODE_HARDWARE:
                led_feedback.enter_programmer_mode(output_port, hardware_profile)
            elif hardware_profile == "apc_mini_mk2":
                led_feedback.forget_apc_introduction(output_port)
        except Exception:
            pass  # best-effort, même logique que le retour LED (led_feedback.on_dmx_written)


def resume_listening() -> None:
    """Rétablit l'écoute sur tous les Devices MIDI qui ont un `port_name` configuré —
    à appeler une fois au démarrage du serveur (cf. `main.py::_lifespan`).

    Avant ce correctif, l'écoute ne démarrait QUE via `learn()` ("MIDI Learn"),
    jamais au démarrage du process — un redémarrage du serveur (déploiement,
    crash, ou simplement recharger du code) rendait alors TOUS les contrôles
    physiques déjà liés silencieusement injoignables, sans la moindre erreur,
    jusqu'à un nouveau MIDI Learn manuel sur chacun. Repéré par François le
    13/09/2026 après un redémarrage fait en cours de session : plus aucun
    contrôle de son APC mini mk2 (déjà lié depuis des jours) ne répondait en
    Player, cf. .dev/BUGS.md BUG-017."""
    try:
        with Session(_engine) as session:
            devices = session.exec(select(Device).where(Device.kind == "midi")).all()
            seen_ports: set[str] = set()
            for device in devices:
                port_name = device.config.get("port_name")
                if not port_name or port_name in seen_ports:
                    continue
                seen_ports.add(port_name)
                try:
                    midi.start_listening(
                        port_name, _on_message, on_ready=lambda pn=port_name: _reinitialize_hardware(pn)
                    )
                except Exception:
                    # Un Device configuré mais pas branché au démarrage (port absent du
                    # système) ne doit jamais empêcher le serveur de démarrer — cf.
                    # `outputs.midi.check_reconnects`, qui rouvrira le port dès qu'il
                    # apparaîtra (branchement après coup).
                    _logger.warning("Impossible d'écouter %s au démarrage (pas branché ?)", port_name)
                # BUG-042 : ouvrir plusieurs ports CoreMIDI réels coup sur coup (plusieurs
                # Devices avec de vrais port_name distincts, ex. deux projets sur le même
                # contrôleur physique) peut interbloquer le process au démarrage — le thread
                # principal reste coincé dans `MIDIInputPortCreate` (CoreMIDI) pendant qu'un
                # thread de callback d'un port déjà ouvert attend le GIL pour livrer un
                # message temps réel déjà en vol (constaté avec `sample`, reproductible à
                # coup sûr avec du vrai matériel branché). Une pause courte entre deux
                # ouvertures laisse le temps à CoreMIDI de finir de notifier les receivers
                # déjà enregistrés avant d'en ajouter un nouveau — mitigation, pas une
                # correction du fond (probablement une limite de `python-rtmidi`/CoreMIDI,
                # hors de portée d'un correctif applicatif ce soir).
                time.sleep(0.2)
    except Exception:
        # Défensif : une erreur DB (ou autre) ici ne doit jamais empêcher le
        # serveur de démarrer — le pire cas reste l'ancien comportement (écoute
        # à établir manuellement via un MIDI Learn), pas un serveur qui refuse
        # de démarrer.
        _logger.exception("resume_listening() a échoué, écoute MIDI non rétablie au démarrage")


async def learn(device: Device, timeout: float = 10.0) -> dict:
    """Écoute le prochain appui sur le port du Device et renvoie la liaison
    résultante (sans l'enregistrer — à l'appelant de PATCHer le Widget).
    Lève `asyncio.TimeoutError` si rien n'est reçu dans le délai, `ValueError`
    si le Device n'a pas de `port_name` configuré."""
    port_name = device.config.get("port_name")
    if not port_name:
        raise ValueError("Ce Device n'a pas de port_name configuré")

    midi.start_listening(port_name, _on_message, on_ready=lambda: _reinitialize_hardware(port_name))
    future: asyncio.Future = asyncio.get_running_loop().create_future()
    _learn_waiters[port_name] = future
    try:
        message = await asyncio.wait_for(future, timeout)
    finally:
        _learn_waiters.pop(port_name, None)

    return {"device_id": device.id, **_signature(message)}
