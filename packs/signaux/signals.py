"""Les signaux en cours, un par poste, et les pages ouvertes qui les suivent.

Un poste est un nom dans un projet : deux widgets du même nom dans deux vues d'un projet montrent le
même signal, deux projets qui ont chacun un poste « Cour » ne se croisent pas.

Un signal ancien ne doit jamais passer pour un nouveau. D'où :
- chaque envoi est un `geste`, un identifiant neuf. Le téléphone dit lequel il affiche et auquel il a
  répondu : un « Prêt » d'avant ne vaut pas pour le signal d'après ;
- chaque état porte son âge (`depuis`) et l'heure du serveur (`t`) : un message resté bloqué dans le
  réseau se reconnaît à l'arrivée (`ui/clock.ts`), dans les deux sens ;
- rien n'est écrit sur le disque : un serveur relancé repart au repos.

L'état part entier à chaque changement et toutes les `BEAT` secondes : un silence plus long veut dire
que la liaison est morte, même si le navigateur la croit ouverte.
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from fastapi import WebSocket
from pydantic import BaseModel, Field, ValidationError
from sqlmodel import Session, select

from models import Project, View, Widget

BEAT = 1.0
SILENCE = 4.0  # un téléphone muet plus longtemps n'est plus compté
LATE = 3.0  # un ordre plus vieux est resté bloqué dans le réseau : trop tard pour l'exécuter

Post = tuple[int | None, str]


@dataclass
class _Signal:
    signal: str = "repos"
    geste: str = ""
    at: float = 0.0
    ready: set[str] = field(default_factory=set)  # les téléphones qui ont répondu « Prêt »


@dataclass(eq=False)
class _Page:
    """Une page ouverte. `phone` est vide pour un widget de régie."""

    post: Post
    phone: str = ""
    visible: bool = False
    shown: str = ""
    heard: float = 0.0
    changed: asyncio.Event = field(default_factory=asyncio.Event)


class Order(BaseModel):
    """Ce qu'envoie la régie. `t` : l'heure du serveur au moment de l'appui."""

    signal: Literal["repos", "prepare", "top"]
    geste: str = Field(min_length=1, max_length=40)
    t: float


class Report(BaseModel):
    """Ce que répond un téléphone : le geste qu'il affiche, et celui auquel il a dit « Prêt »."""

    visible: bool
    geste: str = Field(max_length=40)
    pret: str = Field(default="", max_length=40)


_signals: dict[Post, _Signal] = {}
_pages: set[_Page] = set()


def post(project_id: int | None, name: str) -> Post:
    return project_id, name.strip().casefold()


def list_posts(session: Session) -> list[dict]:
    """Les postes de tous les projets : un téléphone n'a pas à savoir quel projet la régie a ouvert."""
    rows = session.exec(
        select(Widget.style, Project.id, Project.name)
        .join(View, Widget.view_id == View.id)
        .join(Project, View.project_id == Project.id)
        .where(Widget.kind == "signal", View.is_template == False)  # noqa: E712
    ).all()
    found: dict[Post, dict] = {}
    for style, project_id, project in rows:
        name = str((style or {}).get("label") or "").strip()
        if name:
            found.setdefault(post(project_id, name), {"projet_id": project_id, "projet": project, "nom": name})
    return sorted(found.values(), key=lambda p: (p["projet"].casefold(), p["projet_id"], p["nom"].casefold()))


def _wake(key: Post) -> None:
    for page in _pages:
        if page.post == key:
            page.changed.set()


def send(key: Post, order: Order) -> None:
    current = _signals.get(key)
    if time.monotonic() - order.t > LATE or (current and current.geste == order.geste):
        return
    _signals[key] = _Signal(order.signal, order.geste, time.monotonic())
    _wake(key)


def hear(page: _Page, report: Report) -> None:
    signal = _signals.get(page.post)
    answers = bool(signal and signal.signal == "prepare" and report.pret == signal.geste)
    changed = (page.visible, page.shown) != (report.visible, report.geste)
    page.visible, page.shown, page.heard = report.visible, report.geste, time.monotonic()
    if answers and page.phone not in signal.ready:
        signal.ready.add(page.phone)
        changed = True
    if changed:
        _wake(page.post)


def _state(key: Post) -> dict:
    signal = _signals.get(key, _Signal())
    now = time.monotonic()
    return {
        "t": round(now, 3),
        "signal": signal.signal,
        "geste": signal.geste,
        "depuis": round(now - signal.at, 1) if signal.geste else 0.0,
    }


def booth_state(key: Post) -> dict:
    """Pour la régie. Seul un téléphone dont l'écran est visible et qui répond encore compte : un
    « Prêt » de quelqu'un qu'on ne peut plus joindre n'aide personne."""
    now = time.monotonic()
    signal = _signals.get(key, _Signal())
    live = [p for p in _pages if p.post == key and p.phone and p.visible and now - p.heard < SILENCE]
    phones = {p.phone for p in live}
    return {
        **_state(key),
        "telephones": len(phones),
        "recus": len({p.phone for p in live if p.shown == signal.geste}),
        "prets": len(phones & signal.ready),
    }


def phone_state(key: Post, phone: str, exists: bool) -> dict:
    return {**_state(key), "pret": phone in _signals.get(key, _Signal()).ready, "existe": exists}


async def _push(ws: WebSocket, page: _Page, read: Callable[[], dict]) -> None:
    while True:
        page.changed.clear()
        await ws.send_json(read())
        try:
            await asyncio.wait_for(page.changed.wait(), BEAT)
        except TimeoutError:
            pass


async def serve(
    ws: WebSocket, page: _Page, pages: set, wake: Callable[[Post], None],
    read: Callable[[], dict], receive: Callable[[str], None],
) -> None:
    """Chaque page a sa tâche d'envoi : un téléphone lent ne retarde ni la régie ni les autres."""
    await ws.accept()
    pages.add(page)
    pusher = asyncio.create_task(_push(ws, page, read))
    try:
        while True:
            text = await ws.receive_text()
            try:
                receive(text)
            except ValidationError:
                pass  # message illisible : ignoré, l'état renvoyé dira que rien n'a changé
    except Exception:
        pass  # page fermée (`WebSocketDisconnect`, ou `RuntimeError` si elle part pendant un envoi)
    finally:
        pages.discard(page)
        wake(page.post)
        pusher.cancel()
        await asyncio.gather(pusher, return_exceptions=True)


async def serve_booth(ws: WebSocket, key: Post) -> None:
    await serve(
        ws, _Page(key), _pages, _wake,
        lambda: booth_state(key), lambda text: send(key, Order.model_validate_json(text)),
    )
