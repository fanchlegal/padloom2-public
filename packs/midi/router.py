"""Routes propres au MIDI : lister les ports de la machine, apprendre un geste physique."""

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from db import get_session
from services import devices as devices_service

from . import dispatch, transport

router = APIRouter(prefix="/api/midi", tags=["midi"])


class LearnedBinding(BaseModel):
    device_id: int
    message: str
    note: int | None = None
    controller: int | None = None
    channel: int


@router.get("/ports", response_model=list[str])
def list_ports() -> list[str]:
    return transport.list_device_ports()


@router.post("/devices/{device_id}/learn", response_model=LearnedBinding)
async def learn(device_id: int, timeout: float = 10.0, session: Session = Depends(get_session)) -> dict:
    """Écoute le prochain appui sur le port du Device et renvoie la liaison détectée — à
    l'appelant de l'enregistrer ensuite via `POST /api/bindings` (kind « midi »)."""
    device = devices_service.get_device(session, device_id)
    if device.kind != "midi":
        raise HTTPException(status_code=400, detail="Ce device n'est pas de type MIDI")
    try:
        return await dispatch.learn(device, timeout=timeout)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except asyncio.TimeoutError:
        raise HTTPException(status_code=408, detail="Rien reçu sur ce port dans le délai imparti")
