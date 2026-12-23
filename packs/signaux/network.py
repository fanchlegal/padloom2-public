"""L'adresse par laquelle un téléphone peut joindre padloom2, quand la page est ouverte en `localhost`."""

import socket
from collections.abc import Iterable

from cli import _lan_ip


def _other_ip() -> str | None:
    """Sans route par défaut (un switch et une borne wifi, pas de box), `_lan_ip` ne trouve rien."""
    try:
        found = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return None
    return next((a[4][0] for a in found if not a[4][0].startswith("127.")), None)


def _answers(ip: str, port: int) -> bool:
    try:
        socket.create_connection((ip, port), timeout=1).close()
        return True
    except OSError:
        return False


def reachable(ports: Iterable[int | None]) -> dict:
    """Le premier port qui répond à l'adresse réseau : un serveur qui n'écoute que sur 127.0.0.1 n'y
    répond pas, quelle que soit la façon dont il a été lancé."""
    # ponytail: une seule carte réseau, celle de la route par défaut. Pour une autre, ouvrir la page
    # par l'adresse de celle-là : les QR codes la gardent.
    ip = _lan_ip() or _other_ip()
    return {"ip": ip, "port": next((p for p in ports if ip and p and _answers(ip, p)), None)}
