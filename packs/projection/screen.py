"""Ce qui est à l'écran, et les pages projetées qui le suivent (`/ws/projection`).

L'état vit ici, pas dans la page : elle le retrouve après un rechargement ou une coupure. Il part
**entier** à chaque changement, et toutes les `BEAT` secondes même sans changement. Ce rappel sert
à deux choses : la page sait que la liaison vit (un câble débranché ne ferme pas un WebSocket), et
un fichier qui n'a pas pu se charger est redemandé.

Une clé du message par couche, pour qu'un geste sur l'une ne touche pas à l'autre. `fond`, tenue ici :
l'image, la vidéo, la caméra, ou le noir. `surtitre` : `surtitles.py`. C'est `router.py` qui les assemble.

La régie suit les surtitres par le même mécanisme, sur un autre canal (`/ws/projection/surtitres`).

Ce qui dépend de l'ordinateur qui projette (le calage de l'image, la caméra choisie) n'est pas ici :
son navigateur le garde (`ui/settings.ts`).

La page répond à chaque message par ce qu'elle arrive à faire (`reports`) : le public ne doit rien
voir d'un problème, la régie si.
"""

import asyncio
import json
import secrets
import time
from collections.abc import Callable

from fastapi import WebSocket

BEAT = 2.0
_STATES = {"ok", "charge", "fini", "illisible"}
_TROUBLES = {"http", "autoriser", "refusee", "absente", "muette"}  # pourquoi la caméra ne vient pas


class _Page:
    """Une page projetée ouverte, ou un widget de régie : lui ne rend pas compte (`report` vide)."""

    def __init__(self) -> None:
        self.changed = asyncio.Event()
        self.report: dict | None = None
        self.heard = 0.0


# None : personne n'a encore rien demandé depuis le démarrage du serveur. La page garde alors ce
# qu'elle montre, pour qu'un redémarrage en plein spectacle ne se voie pas.
_fond: dict | None = None
_started = 0.0  # quand la vidéo en cours a été demandée (horloge monotone)
_pages: set[_Page] = set()


def _set(fond: dict) -> None:
    global _fond, _started
    _fond, _started = fond, time.monotonic()
    wake()


def wake() -> None:
    """Quelque chose a changé : chaque page reçoit le nouvel état tout de suite."""
    for page in _pages:
        page.changed.set()


def show(image_url: str | None, fade: float = 0.0) -> None:
    """Met une image à l'écran, ou le noir (`None`). À appeler depuis la boucle du serveur."""
    _set({"image": image_url, "fondu": max(0.0, fade)})


def play(video_url: str, end: str, fade: float = 0.0) -> None:
    """Met une vidéo à l'écran, depuis son début. `end`, à la fin : `garde` (la dernière image
    reste), `noir` ou `boucle`. Chaque appel est un `geste` : la même vidéo redemandée repart."""
    _set({"video": video_url, "fin": end, "geste": secrets.token_hex(4), "fondu": max(0.0, fade)})


def camera(fade: float = 0.0) -> None:
    """Met à l'écran la caméra de chaque ordinateur qui projette."""
    _set({"camera": True, "fondu": max(0.0, fade)})


def state() -> dict:
    if _fond is None or "video" not in _fond:
        return {"fond": _fond}
    # Depuis quand elle joue : une page rechargée la reprend là, celle qui la joue déjà l'ignore.
    return {"fond": {**_fond, "depuis": round(time.monotonic() - _started, 2)}}


def asked() -> str | None:
    """L'adresse du fichier demandé, `camera`, `noir`, ou None si rien ne l'a été."""
    if _fond is None:
        return None
    return "camera" if "camera" in _fond else _fond.get("video") or _fond.get("image") or "noir"


def reports() -> list[dict]:
    """Ce que dit chaque page ouverte. Une page muette (câble débranché) n'est plus comptée."""
    now = time.monotonic()
    return [p.report for p in _pages if p.report and now - p.heard < 3 * BEAT]


def _read_report(text: str) -> dict | None:
    try:
        data = json.loads(text)
        trouble = data.get("camera")
        report = {
            "etat": data["etat"],
            "son": data["son"] is True,
            "camera": trouble if isinstance(trouble, str) and trouble in _TROUBLES else None,
            "reglage": data.get("reglage") is True,
        }
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    return report if isinstance(report["etat"], str) and report["etat"] in _STATES else None


async def _push(ws: WebSocket, changed: asyncio.Event, read: Callable[[], dict]) -> None:
    while True:
        changed.clear()
        await ws.send_json(read())
        try:
            await asyncio.wait_for(changed.wait(), BEAT)
        except TimeoutError:
            pass


async def serve(
    ws: WebSocket, read: Callable[[], dict], heard: Callable[[dict], None] | None = None
) -> None:
    """Une page ouverte, à qui on envoie ce que rend `read`. Chacune a sa tâche d'envoi : un écran
    lent ne retarde ni un pad ni les autres écrans, et ne reçoit que le dernier état.

    `heard` reçoit chaque compte rendu ; sans lui, la page n'est pas comptée comme un écran."""
    await ws.accept()
    page = _Page()
    _pages.add(page)
    pusher = asyncio.create_task(_push(ws, page.changed, read))
    try:
        while True:
            text = await ws.receive_text()
            report = _read_report(text)
            if report and heard:
                page.report, page.heard = report, time.monotonic()
                heard(json.loads(text))
    except Exception:
        pass
    finally:
        _pages.discard(page)
        pusher.cancel()
