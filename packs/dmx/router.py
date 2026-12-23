"""Routes propres au DMX : lister les ports série de la machine, lire l'état d'un univers, et les
liaisons des pages « Table lumière » et « Mémoires »."""

from fastapi import APIRouter, Depends, WebSocket
from pydantic import BaseModel
from sqlmodel import Session

from db import get_session
from services import devices as devices_service

from . import entities, patch, preview, table, transport


class SceneEntry(BaseModel):
    device_id: int
    channel: int
    value: int


router = APIRouter(prefix="/api/dmx", tags=["dmx"])


@router.get("/ports", response_model=list[str])
def list_ports() -> list[str]:
    return transport.list_serial_ports()


@router.get("/devices/{device_id}/state", response_model=list[int])
def get_state(device_id: int, session: Session = Depends(get_session)) -> list[int]:
    """Les 512 canaux du buffer de sortie de cet univers."""
    devices_service.get_device(session, device_id)
    return transport.get_channels(device_id)


@router.get("/patch-alerts", response_model=list[patch.Alert])
def patch_alerts(project_id: int, session: Session = Depends(get_session)) -> list[patch.Alert]:
    return patch.alerts(entities.fixtures(session, project_id))


@router.get("/in-place", response_model=list[SceneEntry])
def light_in_place(project_id: int, session: Session = Depends(get_session)) -> list[dict]:
    return preview.in_place(entities.fixtures(session, project_id))


# Sous `/ws` et pas `/api` : c'est là que le serveur de dev relaie les WebSocket.
live_router = APIRouter(tags=["dmx"])


@live_router.websocket("/ws/dmx/table/{device_id}")
async def table_live(ws: WebSocket, device_id: int, session: Session = Depends(get_session)) -> None:
    await table.serve(ws, device_id, session.get_bind())


@live_router.websocket("/ws/dmx/preview")
async def preview_live(ws: WebSocket, session: Session = Depends(get_session)) -> None:
    await preview.serve(ws, session.get_bind())
