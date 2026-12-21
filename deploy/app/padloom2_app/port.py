"""Le port de l'app à double-cliquer : 8000 au premier lancement, ou le suivant libre s'il est pris,
puis toujours le même — les tablettes gardent l'adresse en favori. Bibliothèque standard seule,
pour se tester sans Toga."""

import json
import socket
import urllib.request
from pathlib import Path

DEFAULT = 8000


def taken(port: int) -> bool:
    # macOS accepte d'écouter sur 0.0.0.0 même si 127.0.0.1 est déjà pris (un `uvicorn` de dev) :
    # `localhost` irait alors à l'autre serveur. On teste donc « quelqu'un répond-il ? », pas bind().
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.3).close()
        return True
    except OSError:
        return False


def is_padloom(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
            return json.load(r) == {"status": "ok"}
    except (OSError, ValueError):
        return False


def remembered(path: Path) -> int:
    try:
        return int(path.read_text())
    except (OSError, ValueError):
        return DEFAULT


def free_from(port: int) -> int:
    # ponytail: on monte un par un ; borné par 65535, jamais atteint en pratique
    while taken(port) and port < 65535:
        port += 1
    return port
