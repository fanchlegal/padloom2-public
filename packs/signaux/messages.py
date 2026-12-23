"""Les messages tout prêts entre la régie et les coulisses, et les écrans qui les affichent.

Un poste est un nom dans un projet, comme pour les signaux. Chaque poste a **un** message en place, le
dernier : « Prêt » après « Attends » le remplace, sinon l'écran d'en face garderait une consigne périmée.
Tous les postes du projet voient ceux des autres.

Les téléphones des coulisses (`phone.py`) lisent les mêmes messages, et n'en envoient qu'un, « Problème ».
Il a sa case à part, une par poste : un « Prêt » touché sur la tablette du plateau ne doit pas effacer le
« Problème » de quelqu'un d'autre au même poste.

Mêmes gardes que `signals.py` : un `geste` par envoi, l'âge et l'heure du serveur dans chaque état, un ordre
trop vieux jeté, rien sur le disque.
"""

import time
from dataclasses import dataclass, field
from typing import Annotated, Literal

from fastapi import WebSocket
from pydantic import BaseModel, Field, TypeAdapter
from sqlmodel import Session, select

from models import View, Widget

from .signals import LATE, SILENCE, Post, _Page, post, serve

Id = Annotated[str, Field(min_length=1, max_length=40)]


# Un écran qui peut toucher un message : les widgets d'un poste n'en font qu'un (téléphone vide), chaque
# téléphone est le sien. Deux téléphones d'un poste sont dans deux poches.
Device = tuple[Post, str]


@dataclass
class _Sent:
    name: str
    message: str  # vide : retiré
    geste: str
    at: float
    seen: dict[Device, str] = field(default_factory=dict)  # ceux qui l'ont touché, et le nom de leur poste


@dataclass(eq=False)
class Screen(_Page):
    name: str = ""
    showing: frozenset[str] = frozenset()

    @property
    def device(self) -> Device:
        return self.post, self.phone


@dataclass
class Posts:
    """Les postes d'un projet qui existent encore."""

    messages: set[Post]
    signals: dict[Post, str]  # et leur nom

    @property
    def reachable(self) -> bool:
        """Un widget *Messages* existe : sans lui, « Problème » ne s'afficherait nulle part."""
        return any(name for _, name in self.messages)


class Message(BaseModel):
    """Un message envoyé. `t` : l'heure du serveur au moment de l'appui."""

    message: Literal["", "pret", "attends", "probleme", "retard"]
    geste: Id
    t: float


class Seen(BaseModel):
    """Ce que répond un écran : les gestes qu'il affiche, et ceux que quelqu'un a touchés."""

    visible: bool
    affiche: list[Id] = Field(max_length=50)
    vu: list[Id] = Field(max_length=50)


_FROM_SCREEN = TypeAdapter(Message | Seen)

_sent: dict[Post, _Sent] = {}
_problems: dict[Post, _Sent] = {}  # ceux des téléphones
_screens: set[Screen] = set()


def _wake(key: Post) -> None:
    for screen in _screens:
        if screen.post[0] == key[0]:
            screen.changed.set()


def join(screen: Screen) -> None:
    _screens.add(screen)


def leave(screen: Screen) -> None:
    _screens.discard(screen)
    _wake(screen.post)


def problem_of(key: Post) -> _Sent | None:
    return _problems.get(key)


def send(screen: Screen, order: Message) -> None:
    box = _problems if screen.phone else _sent
    current = box.get(screen.post)
    if time.monotonic() - order.t > LATE or (current and current.geste == order.geste):
        return
    box[screen.post] = _Sent(screen.name, order.message, order.geste, time.monotonic())
    _wake(screen.post)


def _inbox(screen: Screen) -> list[tuple[Post, _Sent]]:
    """Ce que les autres disent à cet écran. Le « Problème » d'un téléphone va aux widgets, le sien compris,
    jamais aux autres téléphones : « vu » par Cour ne voudrait pas dire que la régie le sait."""
    project = screen.post[0]
    said = [(key, sent) for key, sent in _sent.items() if key[0] == project and key != screen.post]
    if screen.phone:
        return sorted(said, key=lambda item: item[1].at)  # un à la fois : le plus ancien d'abord
    problems = [(key, sent) for key, sent in _problems.items() if key[0] == project]
    return sorted(said + problems, key=lambda item: item[0][1])


def hear(screen: Screen, report: Seen) -> None:
    showing = frozenset(report.affiche)
    changed = (screen.visible, screen.showing) != (report.visible, showing) or not alive(screen)
    screen.visible, screen.showing, screen.heard = report.visible, showing, time.monotonic()
    for _, sent in _inbox(screen):
        if sent.geste in report.vu and screen.device not in sent.seen:
            sent.seen[screen.device] = screen.name
            changed = True
    if changed:
        _wake(screen.post)


def receive(screen: Screen, text: str) -> None:
    said = _FROM_SCREEN.validate_json(text)
    if isinstance(said, Message):
        send(screen, said)
    else:
        hear(screen, said)


def alive(screen: Screen) -> bool:
    return screen.visible and time.monotonic() - screen.heard < SILENCE


def _tally(names: dict[Post, str], done: set[Device], live: set[Device]) -> list[str]:
    """Les postes où c'est fait. « Plateau (1 sur 2) » : la tablette, mais pas encore le téléphone."""
    found = []
    for key, name in names.items():
        did = {d for d in done if d[0] == key}
        everyone = did | {d for d in live if d[0] == key}
        if did:
            found.append(name if did == everyone else f"{name} ({len(did)} sur {len(everyone)})")
    return sorted(found)


def state(screen: Screen, posts: Posts) -> dict:
    """Un message d'un poste renommé ne pourrait plus être retiré : il n'est plus montré."""
    now = time.monotonic()
    project, key = screen.post[0], screen.post
    facing = [
        s for s in _screens
        if s.post[0] == project and alive(s) and (
            # Le « Problème » d'un téléphone s'adresse aux widgets ; un widget, à tous les autres postes.
            not s.phone if screen.phone else s.post != key and (not s.phone or s.post in posts.signals)
        )
    ]
    # Un nom par poste, même s'il a plusieurs écrans : celui du widget d'abord.
    names = {s.post: s.name for s in sorted(facing, key=lambda s: (not s.phone, s.name))}
    live = {s.device for s in facing}
    mine = (_problems if screen.phone else _sent).get(key)
    moi = None
    if mine:
        seen = set(mine.seen)
        shown = seen | {s.device for s in facing if mine.geste in s.showing}
        everyone = {**{device[0]: name for device, name in mine.seen.items()}, **names}
        moi = {
            "message": mine.message,
            "geste": mine.geste,
            "depuis": round(now - mine.at, 1),
            "affiche": _tally(names, shown, live),
            "vus": _tally(everyone, seen, live),
        }
    return {
        "t": round(now, 3),
        "presents": sorted(names.values()),
        "moi": moi,
        "autres": [
            {
                "de": f"{sent.name} (téléphone)" if by_phone else sent.name,
                "message": sent.message,
                "geste": sent.geste,
                "depuis": round(now - sent.at, 1),
                "vu": screen.device in sent.seen,
            }
            for other, sent in _inbox(screen)
            for by_phone in [_problems.get(other) is sent]
            if sent.message and other in (posts.signals if by_phone else posts.messages)
        ],
    }


def read_posts(session: Session, project_id: int | None) -> Posts:
    rows = session.exec(
        select(Widget.kind, Widget.style, View.is_template)
        .join(View, Widget.view_id == View.id)
        .where(Widget.kind.in_(["messages", "signal"]), View.project_id == project_id)
    ).all()
    posts = Posts(set(), {})
    for kind, style, is_template in rows:
        name = str((style or {}).get("label") or "").strip()
        if kind == "messages":
            posts.messages.add(post(project_id, name))
        elif name and not is_template:
            posts.signals.setdefault(post(project_id, name), name)
    return posts


async def serve_screen(ws: WebSocket, project_id: int | None, name: str, bind: object) -> None:
    screen = Screen(post(project_id, name), name=name.strip())

    def read() -> dict:
        with Session(bind) as session:
            return state(screen, read_posts(session, project_id))

    await serve(ws, screen, _screens, _wake, read, lambda text: receive(screen, text))
