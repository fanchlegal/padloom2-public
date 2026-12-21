"""La commande `padloom2` (paquet installé par `uv tool install`) : lance le serveur et dit quelle
adresse ouvrir. En copie du dépôt, on continue de lancer `uvicorn main:app` depuis `backend/`."""

import argparse
import socket
import sys
from pathlib import Path


def _lan_ip() -> str | None:
    # Une socket UDP « connectée » n'envoie rien : elle donne juste l'interface de la route par défaut.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(prog="padloom2", description="Lance le serveur padloom2.")
    parser.add_argument("--host", default="0.0.0.0", help="interface d'écoute (défaut : toutes)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    # Les modules du backend s'importent par leur nom court (`import db`), comme depuis `backend/`.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import uvicorn

    print(f"padloom2 — ouvre http://localhost:{args.port}", flush=True)
    ip = _lan_ip()
    if ip and args.host in ("0.0.0.0", "::"):
        print(f"           depuis un autre appareil du réseau : http://{ip}:{args.port}", flush=True)
    uvicorn.run("main:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
