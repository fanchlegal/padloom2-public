"""Envoi et écoute MIDI via mido.

La construction des messages (`build_message`) est pure et testable sans aucun
matériel. L'envoi réel (`send`) nécessite un port MIDI ouvert par le système
(physique ou virtuel) — non disponible au tout début de ce projet (cf.
.dev/DECISIONS.md DEC-08), mais un APC mini mk2 est maintenant détecté sur la
machine de dev (`list_ports`/`list_input_ports`).

L'écoute (`start_listening`) lit les ports en file (`rtmidi.MidiIn` sans callback), relue
toutes les quelques ms par un thread unique (`_poll_loop`) : CoreMIDI n'a jamais besoin du GIL
pour livrer un message, ce qui supprime l'interblocage à l'ouverture d'un port (BUG-042/051).
Les callbacks de l'appelant tournent sur ce thread, PAS sur l'event loop asyncio — à l'appelant
de rebasculer sur le loop si besoin (cf. `dispatch.py`, `asyncio.run_coroutine_threadsafe`).
"""

import ctypes
import sys
import threading
import time
from typing import Callable

import mido
import rtmidi

_ports: dict[str, "mido.ports.BaseOutput"] = {}
_input_ports: dict[str, "mido.ports.BaseInput"] = {}
_input_callbacks: dict[str, Callable[[str, "mido.Message"], None]] = {}
_on_ready_callbacks: dict[str, Callable[[], None]] = {}
_last_seen_input_ports: set[str] | None = None

# Toute opération qui touche mido/rtmidi (ouvrir un port, envoyer, lister,
# rouvrir après reconnexion) passe par ce verrou — cf. .dev/BUGS.md BUG-024 :
# plusieurs onglets Player ouverts en même temps déclenchent des resynchros LED
# concurrentes (chacune dans son propre thread via `asyncio.to_thread`), et
# rtmidi/CoreMIDI n'est pas garanti thread-safe pour des accès simultanés
# (deux `send()`, ou un `send()` en même temps qu'un `check_reconnects()` sur
# la boucle asyncio). Un `RLock` (pas un `Lock` simple) car `on_ready` (appelé
# depuis `start_listening`, potentiellement déjà sous le verrou) peut lui-même
# rappeler `send()` (ex. `led_feedback.enter_programmer_mode`).
_midi_lock = threading.RLock()


_POLL_SECONDS = 0.002
_poller: threading.Thread | None = None


class _InputPort:
    """Port d'entrée en mode file : aucun callback Python, donc rien qui attende le GIL côté CoreMIDI."""

    def __init__(self, name: str) -> None:
        self._rt = rtmidi.MidiIn()
        self._rt.ignore_types(False, False, True)
        # ponytail: nom tel que listé par rtmidi ; mido suffixe les homonymes (" 1"), non géré
        self._rt.open_port(self._rt.get_ports().index(name))
        self.closed = False

    def poll(self) -> "mido.Message | None":
        raw = self._rt.get_message()
        return mido.Message.from_bytes(raw[0]) if raw else None

    def close(self) -> None:
        self.closed = True
        self._rt.close_port()


def _open_input(name: str) -> _InputPort:
    return _InputPort(name)


def _poll_loop() -> None:
    while True:
        with _midi_lock:
            ports = [(n, p) for n, p in _input_ports.items() if not p.closed]
        idle = True
        for name, port in ports:
            for _ in range(256):  # borne : un port bavard ne doit pas affamer les autres
                try:
                    with _midi_lock:
                        message = None if port.closed else port.poll()
                except Exception:
                    break  # message illisible ou port mort : on passe au suivant
                if message is None:
                    break
                idle = False
                callback = _input_callbacks.get(name)
                if callback is not None:
                    try:
                        callback(name, message)
                    except Exception:
                        pass  # un callback qui plante ne doit jamais tuer l'écoute de tous les ports
        if idle:
            time.sleep(_POLL_SECONDS)


def _ensure_poller() -> None:
    global _poller
    if _poller is None or not _poller.is_alive():
        _poller = threading.Thread(target=_poll_loop, name="midi-poll", daemon=True)
        _poller.start()


def list_ports() -> list[str]:
    with _midi_lock:
        return _named(mido.get_output_names())


def _named(ports: list[str | None]) -> list[str]:
    """Un appareil branché ou débranché pendant la lecture donne un port sans nom (`None`) : l'import
    d'un projet entier était refusé à cause de lui (BUG-150)."""
    return [p for p in ports if p]


def _counterpart(name: str, available: list[str]) -> str:
    """CoreMIDI nomme "X In" le port de sortie et "X Out" le port d'entrée du même
    appareil (Launchpad) ; le nom saisi peut être l'un ou l'autre (BUG-036)."""
    if name in available:
        return name
    for a, b in ((" In", " Out"), (" Out", " In")):
        if name.endswith(a) and name[: -len(a)] + b in available:
            return name[: -len(a)] + b
    return name


def list_device_ports() -> list[str]:
    """Ports proposés à la configuration d'un Device : entrées, plus les sorties sans entrée jumelle."""
    with _midi_lock:
        inputs = _named(mido.get_input_names())
        return inputs + [o for o in _named(mido.get_output_names()) if _counterpart(o, inputs) not in inputs]


if sys.platform == "darwin":
    _cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    _cf.CFRunLoopRunInMode.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_ubyte]
    _cf_default_mode = ctypes.c_void_p.in_dll(_cf, "kCFRunLoopDefaultMode")
else:
    _cf = None


def pump_coremidi() -> None:
    """macOS : fait traiter au thread PRINCIPAL les notifications CoreMIDI en attente.

    Sans ça, la liste des ports d'un processus longue durée reste figée à celle de son
    démarrage : un appareil branché après n'apparaît jamais (BUG-031). Doit être appelé
    depuis le thread principal (l'event loop d'uvicorn), jamais depuis un worker. Mesuré :
    `MIDIRestart()` (thread principal ou worker) ne règle rien, seule cette boucle le fait."""
    if _cf is not None:
        _cf.CFRunLoopRunInMode(_cf_default_mode, 0.0, 1)


def list_input_ports() -> list[str]:
    with _midi_lock:
        return _named(mido.get_input_names())


def build_message(message_type: str, **kwargs) -> mido.Message:
    return mido.Message(message_type, **kwargs)


def _get_port(port_name: str) -> "mido.ports.BaseOutput":
    port = _ports.get(port_name)
    if port is None or port.closed:
        port = mido.open_output(_counterpart(port_name, _named(mido.get_output_names())))
        _ports[port_name] = port
    return port


def send(port_name: str, message: mido.Message) -> None:
    with _midi_lock:
        _get_port(port_name).send(message)


def start_listening(
    port_name: str,
    on_message: Callable[[str, "mido.Message"], None],
    on_ready: Callable[[], None] | None = None,
) -> None:
    """Ouvre une écoute en entrée sur ce port si ce n'est pas déjà fait (idempotent).

    `on_ready`, si fourni, est rappelé juste après CHAQUE ouverture réelle du port
    (première fois, et à chaque réouverture par `check_reconnects` après un
    débranchement) — jamais sur un appel idempotent qui ne rouvre rien. Sert à
    réappliquer un état matériel qui ne survit pas à un cycle d'alimentation USB
    (ex. un Launchpad retombe en mode Live par défaut à chaque rebranchement,
    cf. `midi_dispatch.py::_reinitialize_hardware`, BUG-016/DEC-31)."""
    with _midi_lock:
        _input_callbacks[port_name] = on_message
        if on_ready is not None:
            _on_ready_callbacks[port_name] = on_ready
        if is_listening(port_name):
            return
        _input_ports[port_name] = _open_input(_counterpart(port_name, _named(mido.get_input_names())))
        _ensure_poller()
        hook = _on_ready_callbacks.get(port_name)
        if hook is not None:
            hook()


def stop_listening(port_name: str) -> None:
    with _midi_lock:
        _input_callbacks.pop(port_name, None)
        _on_ready_callbacks.pop(port_name, None)
        port = _input_ports.pop(port_name, None)
        if port is not None:
            port.close()


def is_listening(port_name: str) -> bool:
    port = _input_ports.get(port_name)
    return port is not None and not port.closed


def check_reconnects() -> None:
    """Détecte un appareil MIDI rebranché et rouvre son port d'écoute.

    Un port déjà ouvert (`start_listening`) ne redevient jamais `closed` tout
    seul quand l'appareil est physiquement débranché puis rebranché (rtmidi
    n'est pas notifié de la coupure côté OS) — il reste comme "vivant" mais ne
    reçoit plus jamais rien. On repère la reconnexion en comparant la liste
    système des ports d'entrée d'un appel à l'autre : un port qu'on écoutait
    et qui réapparaît après avoir disparu est forcément une nouvelle instance
    matérielle, donc on ferme l'ancien handle mort et on rouvre.
    """
    global _last_seen_input_ports
    with _midi_lock:
        inputs = list_input_ports()
        current = set(inputs)
        previous = _last_seen_input_ports
        _last_seen_input_ports = current
        if previous is None:
            return  # premier appel : juste établir la référence, rien à réconcilier
        for port_name in [n for n in _input_callbacks if _counterpart(n, inputs) in current - previous]:
            old = _input_ports.pop(port_name, None)
            if old is not None:
                old.close()
            start_listening(port_name, _input_callbacks[port_name])
