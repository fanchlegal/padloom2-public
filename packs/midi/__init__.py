"""Pack MIDI : un kind de Device « midi », la sortie MIDI, l'écoute des contrôleurs
physiques (déclencheurs de kind « midi ») et le retour LED sur pad RGB.

Ce pack est le **puits de retour physique** du noyau : il s'enregistre via
`extensions.register_led_sink`, et un autre pack qui calcule une couleur (le pack DMX depuis
ses projecteurs) l'allume sans jamais importer celui-ci.
"""

import asyncio

import extensions

from . import dispatch, led, router, transport
from .api import MidiApi


def _on_server_loop(coroutine) -> None:
    """Attend `coroutine`, depuis le fil de `view_shown`, sur la boucle du serveur. Écrire aux écrans d'un autre
    fil casse leur liaison si le serveur y écrit au même moment (BUG-129). Pas de serveur (tests) : une boucle à soi."""
    if dispatch._loop is not None and dispatch._loop.is_running():
        asyncio.run_coroutine_threadsafe(coroutine, dispatch._loop).result()
    else:
        asyncio.run(coroutine)


def _on_view_shown(session, view_id: int) -> None:
    led.resync_view_leds(session, view_id)
    # Diffusion WS uniquement (aucune I/O bloquante) : sans danger pour la boucle du serveur.
    _on_server_loop(dispatch.resync_fader_values(session, view_id))


def _on_device_changed(session, device) -> None:
    """L'écoute MIDI ne démarrait qu'au lancement du serveur ou sur un « apprendre » : un port
    changé dans Périphériques (ou créé par un import) restait sourd jusqu'au redémarrage."""
    if device.kind == "midi":
        dispatch.resume_listening()


def setup(app) -> None:
    extensions.register_device_kind(
        "midi", "Contrôleur MIDI", port_key="port_name", list_ports=lambda: transport.list_device_ports()
    )
    extensions.on("device_changed", _on_device_changed)
    # `first` : pose la couleur CONFIGURÉE de chaque widget lié. Un pack qui calcule une
    # couleur live (DMX depuis ses projecteurs) l'écrase ensuite — c'est la priorité voulue.
    extensions.on("view_shown", _on_view_shown, first=True)
    extensions.register_pl_api("midi", MidiApi)
    extensions.register_led_sink(led.set_widget_color)
    extensions.register_led_bulk_sink(led.set_widget_colors)
    if app is not None:
        app.include_router(router.router)


# Un appareil MIDI débranché/rebranché laisse un port d'écoute mort sans aucune notification
# côté rtmidi (cf. transport.py::check_reconnects) — d'où cette veille.
_RECONNECT_POLL_SECONDS = 2.0
_watcher: "asyncio.Task | None" = None


async def _watch_reconnects() -> None:
    while True:
        await asyncio.sleep(_RECONNECT_POLL_SECONDS)
        # Sur le thread principal, pas dans `to_thread` : sans ça la liste des ports MIDI ne se
        # rafraîchit jamais après le démarrage (BUG-031, cf. transport.py::pump_coremidi).
        transport.pump_coremidi()
        # `to_thread` : `check_reconnects` prend `transport._midi_lock` (BUG-024) — si un autre
        # thread le détient déjà (une resynchro LED en cours), l'appeler directement bloquerait
        # la boucle asyncio entière, exactement le gel qu'on cherche à éviter.
        await asyncio.to_thread(transport.check_reconnects)


async def start() -> None:
    global _watcher

    # Le callback mido/rtmidi tourne sur son propre thread ; le dispatch a besoin de l'event
    # loop asyncio du serveur pour y rebasculer en sécurité.
    dispatch.configure(asyncio.get_running_loop())
    dispatch.resume_listening()
    _watcher = asyncio.create_task(_watch_reconnects())


def stop() -> None:
    if _watcher is not None:
        _watcher.cancel()
