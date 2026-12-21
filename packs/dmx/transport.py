"""Envoi DMX (Art-Net UDP et USB série, protocole Enttec DMX USB Pro).

Buffer par Device (fusion des canaux) et throttle USB ~25Hz, comme dans padloom v1
(server/dmx_state.py) — cf. CAHIER_DES_CHARGES.md §6.3 et .dev/DECISIONS.md.
"""

import asyncio
import socket
import threading
import time

ARTNET_PORT = 6454
USB_MIN_INTERVAL = 0.025  # ~40Hz max en USB, un fader glissé vite sature le matériel sinon.

_buffers: dict[int, bytearray] = {}
_last_usb_sent: dict[int, float] = {}
_usb_flush_pending: set[int] = set()
_usb_lock = threading.Lock()  # le Timer de rattrapage et l'appelant écrivent sur le même port série.
_serial_connections: dict[str, object] = {}
_artnet_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
# Dernière destination de chaque univers Art-Net déjà envoyé : device_id -> (hôtes, univers).
# Le renvoi périodique repart de là — un univers jamais envoyé n'est jamais renvoyé.
_artnet_targets: dict[int, tuple[tuple[str, ...], int]] = {}
ARTNET_RESEND_INTERVAL = 1.0  # padloom2 n'envoie qu'au changement : le renvoi fait du silence une perte.


def _get_buffer(device_id: int) -> bytearray:
    if device_id not in _buffers:
        _buffers[device_id] = bytearray(512)
    return _buffers[device_id]


def set_channels(device_id: int, channel_values: dict[int, int]) -> bytearray:
    buffer = _get_buffer(device_id)
    for channel, value in channel_values.items():
        if 1 <= channel <= 512:
            buffer[channel - 1] = max(0, min(255, int(value)))
    return buffer


def get_channels(device_id: int) -> list[int]:
    """État courant du buffer (512 valeurs) — pour l'état initial du Player au
    chargement, avant que le WebSocket ne prenne le relais en direct."""
    return list(_get_buffer(device_id))


def list_serial_ports() -> list[str]:
    from serial.tools import list_ports  # import tardif, même logique que _get_serial

    return [p.device for p in list_ports.comports()]


def build_artnet_packet(universe: int, data: bytes) -> bytes:
    return (
        b"Art-Net\x00"
        + bytes([0x00, 0x50])  # OpCode ArtDMX (0x5000), little-endian
        + bytes([0, 14])  # ProtVerHi, ProtVerLo
        + bytes([0, 0])  # Sequence, Physical
        + bytes([universe & 0xFF, (universe >> 8) & 0x7F])  # SubUni, Net
        + bytes([(len(data) >> 8) & 0xFF, len(data) & 0xFF])  # Length (big-endian)
        + data
    )


def artnet_hosts(host: str) -> tuple[str, ...]:
    """Le champ `host` accepte plusieurs adresses séparées par des virgules (nœud de scène,
    simulateur en `127.0.0.1`…) : une config à un seul hôte reste valide telle quelle."""
    return tuple(h.strip() for h in host.split(",") if h.strip())


def send_artnet(host: str, universe: int, device_id: int, channel_values: dict[int, int]) -> None:
    set_channels(device_id, channel_values)
    _artnet_targets[device_id] = (artnet_hosts(host), universe)
    _write_artnet(device_id)


def _write_artnet(device_id: int) -> None:
    hosts, universe = _artnet_targets[device_id]
    packet = build_artnet_packet(universe, bytes(_get_buffer(device_id)))
    for target in hosts:
        try:
            _artnet_socket.sendto(packet, (target, ARTNET_PORT))
        except OSError:
            pass  # ponytail: un hôte injoignable (réseau coupé) ne doit pas priver les autres


async def resend_artnet_forever() -> None:
    """Renvoie chaque univers Art-Net déjà envoyé, même sans changement, pour qu'un récepteur
    (le simulateur) puisse distinguer « rien ne bouge » de « signal perdu »."""
    while True:
        await asyncio.sleep(ARTNET_RESEND_INTERVAL)
        for device_id in list(_artnet_targets):
            _write_artnet(device_id)


def build_enttec_pro_packet(data: bytes) -> bytes:
    # Label 6 = "Output Only Send DMX Packet Request". +1 pour l'octet start-code DMX512 (0x00).
    length = len(data) + 1
    return (
        bytes([0x7E, 0x06, length & 0xFF, (length >> 8) & 0xFF])
        + bytes([0x00])
        + data
        + bytes([0xE7])
    )


def _get_serial(port: str, baudrate: int = 250000):
    import serial  # import tardif : pas de dépendance dure si aucun device USB n'est utilisé

    conn = _serial_connections.get(port)
    if conn is None or not conn.is_open:
        conn = serial.Serial(port, baudrate=baudrate, timeout=1)
        _serial_connections[port] = conn
    return conn


def _discard_serial(port: str) -> None:
    conn = _serial_connections.pop(port, None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def send_usb(port: str, device_id: int, channel_values: dict[int, int], baudrate: int = 250000) -> None:
    set_channels(device_id, channel_values)
    wait = USB_MIN_INTERVAL - (time.monotonic() - _last_usb_sent.get(device_id, 0.0))
    if wait > 0:
        # Throttlé : le buffer est à jour, mais sans image de rattrapage la dernière valeur d'un
        # geste rapide (fader ramené à 0) n'atteignait jamais le projecteur.
        if device_id not in _usb_flush_pending:
            _usb_flush_pending.add(device_id)
            timer = threading.Timer(wait, _flush_usb, args=(port, device_id, baudrate))
            timer.daemon = True
            timer.start()
        return
    _write_usb(port, device_id, baudrate)


def _flush_usb(port: str, device_id: int, baudrate: int) -> None:
    _usb_flush_pending.discard(device_id)
    _write_usb(port, device_id, baudrate)


def _write_usb(port: str, device_id: int, baudrate: int) -> None:
    with _usb_lock:
        _write_usb_locked(port, device_id, baudrate)


def _write_usb_locked(port: str, device_id: int, baudrate: int) -> None:
    _last_usb_sent[device_id] = time.monotonic()
    packet = build_enttec_pro_packet(bytes(_get_buffer(device_id)))
    conn = _get_serial(port, baudrate)
    try:
        conn.write(packet)
    except Exception:
        # Même symptôme que le MIDI (BUG-016) : un débranchement/rebranchement physique du câble
        # USB fait recréer le device par l'OS, mais pyserial ne le détecte pas — `is_open` reste
        # `True` sur l'ancien descripteur mort, donc `_get_serial` le réutilisait indéfiniment et
        # TOUTE écriture suivante échouait pareil jusqu'au redémarrage du serveur (BUG-039). On
        # jette la connexion en cache et on retente une fois avec une neuve ; si ça échoue encore
        # (device réellement absent), l'erreur remonte normalement.
        _discard_serial(port)
        conn = _get_serial(port, baudrate)
        conn.write(packet)
