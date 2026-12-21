"""Le direct : ce que padloom2 envoie aux projecteurs, reçu comme un nœud Art-Net de plus.

Deux écoutes UDP, sur `127.0.0.1` seulement : l'Art-Net (`SIMU_ARTNET_PORT`, 6454) porte les
niveaux, l'OSC (`SIMU_OSC_PORT`, 9001) porte les commandes `/simu/…`. 0 désactive une écoute ; un
port occupé n'empêche pas le serveur de démarrer. Le simulateur n'émet jamais rien.

Les pages du simulateur reçoivent l'état par leur propre WebSocket (`/ws/simu`), pas par
le canal des Players : seul le **dernier** état part, au plus 40 fois par seconde, et seulement
s'il a changé. « Signal perdu » : plus aucune trame depuis `LOST_AFTER` — padloom2 renvoie son
état chaque seconde même au repos, un silence plus long est donc une vraie perte. N'importe
aucun autre pack (DEC-130).
"""

import asyncio
import logging
import os
import time

from fastapi import WebSocket
from pythonosc.osc_bundle import OscBundle
from pythonosc.osc_message import OscMessage

_logger = logging.getLogger(__name__)

ARTNET_PORT = int(os.environ.get("SIMU_ARTNET_PORT", "6454"))
OSC_PORT = int(os.environ.get("SIMU_OSC_PORT", "9001"))
PUSH_EVERY = 1 / 40
LOST_AFTER = 1.5  # secondes : padloom2 renvoie chaque seconde, une trame manquée ne suffit pas
_OSC_KEPT = 20  # commandes gardées entre deux envois : au-delà, les plus anciennes sont perdues

_frames: dict[int, list[int]] = {}  # univers -> 512 valeurs
_last_at: float | None = None
_dirty = False
_osc: list[list] = []
_clients: set[WebSocket] = set()
_transports: list[asyncio.DatagramTransport] = []
_pusher: asyncio.Task | None = None


def decode_artnet(data: bytes) -> tuple[int, bytes] | None:
    """`(univers, canaux)` d'une trame ArtDMX ; `None` pour tout autre paquet (ArtPoll…)."""
    if len(data) < 18 or data[:8] != b"Art-Net\x00" or data[8:10] != b"\x00\x50":
        return None
    universe = data[14] | (data[15] & 0x7F) << 8
    length = data[16] << 8 | data[17]
    return universe, data[18 : 18 + min(length, 512)]


def decode_osc(data: bytes) -> list[list]:
    """`[adresse, [arguments]]` de chaque message `/simu/…` d'un datagramme (bundles compris)."""
    if OscBundle.dgram_is_bundle(data):
        return [m for item in OscBundle(data) for m in decode_osc(item.dgram)]
    message = OscMessage(data)
    return [[message.address, list(message.params)]] if message.address.startswith("/simu/") else []


def receive_artnet(data: bytes, now: float | None = None) -> None:
    global _last_at, _dirty
    frame = decode_artnet(data)
    if frame is None:
        return
    universe, channels = frame
    _last_at = time.monotonic() if now is None else now
    values = list(channels) + [0] * (512 - len(channels))
    if _frames.get(universe) != values:
        _frames[universe] = values
        _dirty = True


def receive_osc(data: bytes) -> None:
    _osc.extend(decode_osc(data))
    del _osc[:-_OSC_KEPT]


def signal(now: float | None = None) -> bool:
    """Une trame est arrivée il y a moins de `LOST_AFTER`."""
    now = time.monotonic() if now is None else now
    return _last_at is not None and now - _last_at < LOST_AFTER


def snapshot(now: float | None = None) -> dict:
    """Tout l'état : ce qu'une page reçoit en se connectant."""
    return {"signal": signal(now), "univers": {str(u): v for u, v in _frames.items()}}


_sent_signal: bool | None = None


def next_message(now: float | None = None) -> dict | None:
    """Ce qui a changé depuis le dernier envoi (niveaux, signal, commandes), ou `None`."""
    global _dirty, _sent_signal
    ok = signal(now)
    if not (_dirty or _osc or ok != _sent_signal):
        return None
    message: dict = {"signal": ok}
    if _dirty:
        message["univers"] = {str(u): v for u, v in _frames.items()}
    if _osc:
        message["osc"] = _osc[:]
        _osc.clear()
    _dirty, _sent_signal = False, ok
    return message


async def _send(ws: WebSocket, message: dict) -> None:
    try:
        # ponytail: une page trop lente perd ses envois plutôt que de retarder les autres
        await asyncio.wait_for(ws.send_json(message), PUSH_EVERY * 4)
    except Exception:
        _clients.discard(ws)


async def _push_forever() -> None:
    while True:
        await asyncio.sleep(PUSH_EVERY)
        if not _clients:
            continue
        message = next_message()
        if message is not None:
            await asyncio.gather(*(_send(ws, message) for ws in list(_clients)))


async def serve(ws: WebSocket) -> None:
    """Une page en direct : l'état complet tout de suite, puis les changements."""
    await ws.accept()
    await ws.send_json(snapshot())
    _clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # la page n'envoie rien : on attend juste sa fermeture
    except Exception:
        pass
    finally:
        _clients.discard(ws)


class _Udp(asyncio.DatagramProtocol):
    def __init__(self, receive) -> None:
        self.receive = receive

    def datagram_received(self, data: bytes, addr) -> None:
        try:
            self.receive(data)
        except Exception:
            _logger.warning("Datagramme illisible pour le simulateur, venant de %s", addr)


async def start() -> None:
    global _pusher
    loop = asyncio.get_running_loop()
    for port, receive, what in ((ARTNET_PORT, receive_artnet, "Art-Net"), (OSC_PORT, receive_osc, "OSC")):
        if port == 0:
            continue
        try:
            transport, _ = await loop.create_datagram_endpoint(lambda r=receive: _Udp(r), local_addr=("127.0.0.1", port))
            _transports.append(transport)
        except OSError as exc:
            _logger.error("Simulateur : écoute %s désactivée, port UDP %s indisponible (%s)", what, port, exc)
    _pusher = loop.create_task(_push_forever())


def stop() -> None:
    global _pusher
    for transport in _transports:
        transport.close()
    _transports.clear()
    if _pusher is not None:
        _pusher.cancel()
        _pusher = None
