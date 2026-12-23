"""Le téléphone des coulisses : les signaux de son poste, les messages du projet, et un bouton « Problème ».

Une seule liaison pour les trois : le téléphone sait d'un coup ce qui passe devant, et une coupure se voit
partout en même temps. Le même `Screen` est donc compté des deux côtés, `signals` et `messages`.
"""

import time
from typing import Literal

from fastapi import WebSocket
from pydantic import Field, TypeAdapter
from sqlmodel import Session

from . import messages, signals
from .messages import Id, Message, Screen


class Problem(Message):
    """« Problème », ou son retrait. `vise` : le geste retiré, un autre téléphone a pu en envoyer un neuf."""

    message: Literal["", "probleme"]
    vise: str = Field(default="", max_length=40)


class PhoneReport(signals.Report):
    """`affiche` absent : une page d'avant les messages, restée ouverte. Elle ne compte que pour les signaux."""

    affiche: list[Id] | None = Field(default=None, max_length=50)
    vu: list[Id] = Field(default=[], max_length=50)
    t: float | None = None  # l'heure du serveur au moment du compte rendu


_FROM_PHONE = TypeAdapter(Problem | PhoneReport)


def _wake(page: Screen) -> None:
    signals._wake(page.post)
    messages._wake(page.post)


def receive(page: Screen, text: str) -> None:
    said = _FROM_PHONE.validate_json(text)
    if isinstance(said, Problem):
        current = messages.problem_of(page.post)
        if said.message or (current and current.geste == said.vise):
            messages.send(page, said)
        return
    if said.t is not None and time.monotonic() - said.t > signals.LATE:
        return  # resté bloqué dans le réseau : ni un doigt d'avant la coupure, ni un écran là maintenant
    # Vu avant que `hear` ne le mette à jour : un téléphone revenu, ou éteint, compte des deux côtés.
    changed = page.visible != said.visible or not messages.alive(page)
    signals.hear(page, said)
    if said.affiche is not None:
        messages.join(page)
        messages.hear(page, messages.Seen(visible=said.visible, affiche=said.affiche, vu=said.vu))
    if changed:
        _wake(page)


def state(page: Screen, posts: messages.Posts) -> dict:
    return {
        **signals.phone_state(page.post, page.phone, page.post in posts.signals),
        **messages.state(page, posts),
        "ecrans": posts.reachable,
    }


async def serve(ws: WebSocket, key: signals.Post, phone: str, name: str, bind: object) -> None:
    page = Screen(key, phone, name=name.strip())

    def read() -> dict:
        # Relu à chaque envoi : le poste a pu être renommé ou effacé, et le téléphone doit le dire au
        # lieu d'attendre un signal qui ne viendra plus.
        with Session(bind) as session:
            posts = messages.read_posts(session, key[0])
        page.name = posts.signals.get(key, page.name)
        return state(page, posts)

    try:
        await signals.serve(ws, page, signals._pages, signals._wake, read, lambda text: receive(page, text))
    finally:
        messages.leave(page)
