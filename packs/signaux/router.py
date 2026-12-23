from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, WebSocket
from pydantic import BaseModel
from sqlmodel import Session

from db import get_session
from models import View

from . import messages, network, phone, signals

router = APIRouter(prefix="/api/signaux", tags=["signaux"])
# Sous `/ws` : le verrou de spectacle ne filtre que les requêtes HTTP, et un signal est un geste de jeu.
live_router = APIRouter()

Name = Annotated[str, Query(min_length=1)]


def _view(session: Session, view_id: int) -> View | None:
    """Lue dans une session à part, refermée aussitôt : la liaison dure des heures."""
    with Session(session.get_bind(), expire_on_commit=False) as reading:
        return reading.get(View, view_id)


class PostOut(BaseModel):
    projet_id: int
    projet: str
    nom: str


@router.get("/postes", response_model=list[PostOut])
def list_posts(session: Session = Depends(get_session)) -> list[dict]:
    return signals.list_posts(session)


class NetworkOut(BaseModel):
    ip: str | None
    port: int | None


@router.get("/reseau", response_model=NetworkOut)
def read_network(request: Request, port: Annotated[int, Query(ge=0, le=65535)] = 0) -> dict:
    """`port` : celui de la page, qui peut être celui d'un proxy. Sinon, celui de ce serveur."""
    server = request.scope.get("server")
    return network.reachable([port, server[1] if server else None])


@live_router.websocket("/ws/signaux/regie")
async def booth(ws: WebSocket, vue: int, poste: Name, session: Session = Depends(get_session)) -> None:
    view = _view(session, vue)
    if view is None:
        await ws.close()
        return
    await signals.serve_booth(ws, signals.post(view.project_id, poste))


@live_router.websocket("/ws/signaux/messages")
async def screen(ws: WebSocket, vue: int, poste: Name, session: Session = Depends(get_session)) -> None:
    view = _view(session, vue)
    if view is None:
        await ws.close()
        return
    await messages.serve_screen(ws, view.project_id, poste, session.get_bind())


@live_router.websocket("/ws/signaux/telephone")
async def phone_page(
    ws: WebSocket,
    projet: int,
    poste: Name,
    tel: Annotated[str, Query(min_length=1, max_length=40)],
    session: Session = Depends(get_session),
) -> None:
    await phone.serve(ws, signals.post(projet, poste), tel, poste, session.get_bind())
