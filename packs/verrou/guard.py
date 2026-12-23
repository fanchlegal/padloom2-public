"""Le verrou : son état, et le filtre qui voit passer chaque requête avant toutes les routes.

Le MIDI, l'OSC, les horaires et les blocs n'arrivent pas par une requête : rien ne les arrête.
"""

from pathlib import Path
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

PATH = "/api/verrou"
MESSAGE = "Spectacle verrouillé : déverrouille dans Déclarer → Verrou de spectacle"

_READ = {"GET", "HEAD", "OPTIONS"}
# Jouer n'est pas modifier, d'où que ça vienne : le dernier mot de l'adresse suffit à le dire.
_PLAY = {"trigger", "play", "pause", "resume", "stop", "seek"}

_locked = False


def _marker() -> Path | None:
    """Un fichier vide à côté de la base : là, c'est verrouillé. Le verrou survit ainsi à un
    redémarrage. `None` si la base n'est pas un fichier : il ne vit alors qu'en mémoire."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve().parent / "spectacle-verrouille"


def load() -> None:
    global _locked
    marker = _marker()
    _locked = marker is not None and marker.exists()


def is_locked() -> bool:
    return _locked


def set_locked(locked: bool) -> None:
    """Prend effet même si le fichier ne peut pas être écrit ou effacé (`OSError`, à signaler)."""
    global _locked
    _locked = locked
    marker = _marker()
    if marker is None:
        return
    if locked:
        marker.touch()
    else:
        marker.unlink(missing_ok=True)


def allows(method: str, path: str, referer: str) -> bool:
    """Ce qui passe quand le spectacle est verrouillé : lire, jouer, et tout ce que fait un Player
    (un widget peut avoir ses propres routes, que ce pack n'a pas à connaître)."""
    if method in _READ or path == PATH:
        return True
    if method == "POST" and path.rsplit("/", 1)[-1] in _PLAY:
        return True
    return urlsplit(referer).path.startswith("/player/")


class Guard:
    """En ASGI pur : `@app.middleware` ferait passer chaque pad et chaque vidéo par une file."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            _locked
            and scope["type"] == "http"
            and not allows(scope["method"], scope["path"], Headers(scope=scope).get("referer", ""))
        ):
            await JSONResponse({"detail": MESSAGE}, status_code=423)(scope, receive, send)
            return
        await self.app(scope, receive, send)
