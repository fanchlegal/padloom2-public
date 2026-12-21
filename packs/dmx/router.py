"""Routes propres au DMX : lister les ports série de la machine, lire l'état d'un univers."""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from db import get_session
from services import devices as devices_service

from . import transport

router = APIRouter(prefix="/api/dmx", tags=["dmx"])


@router.get("/ports", response_model=list[str])
def list_ports() -> list[str]:
    return transport.list_serial_ports()


@router.get("/devices/{device_id}/state", response_model=list[int])
def get_state(device_id: int, session: Session = Depends(get_session)) -> list[int]:
    """Les 512 canaux du buffer de sortie de cet univers."""
    devices_service.get_device(session, device_id)
    return transport.get_channels(device_id)
