from fastapi import APIRouter, Depends, status
from sqlmodel import Session

import extensions
from db import get_session
from models import Device
from schemas.device import DeviceCreate, DeviceRead, DeviceUpdate
from services import devices as devices_service

# Le noyau ne connaît aucun protocole : il stocke un nom, un `kind` et une config. Ce qui est
# propre à un protocole — lister les ports d'une machine, lire un buffer DMX, apprendre un
# geste MIDI — vit dans le routeur du pack concerné.
router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("/kinds", response_model=dict)
def list_device_kinds() -> dict:
    """Les `kind` de Device que les packs installés savent piloter, avec leur libellé — de quoi
    remplir un menu sans coder les protocoles en dur côté frontend."""
    return extensions.device_kinds()


@router.get("", response_model=list[DeviceRead])
def list_devices(project_id: int, session: Session = Depends(get_session)) -> list[Device]:
    return devices_service.list_devices(session, project_id)


@router.post("", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
def create_device(data: DeviceCreate, session: Session = Depends(get_session)) -> Device:
    device = devices_service.create_device(session, data)
    # Le pack qui reconnaît son `kind` y réagit (rouvrir une écoute sur un port changé) :
    # sans ça, le noyau devrait écrire `if device.kind == "midi"`.
    extensions.emit("device_changed", session, device)
    return device


@router.get("/{device_id}", response_model=DeviceRead)
def get_device(device_id: int, session: Session = Depends(get_session)) -> Device:
    return devices_service.get_device(session, device_id)


@router.patch("/{device_id}", response_model=DeviceRead)
def update_device(device_id: int, data: DeviceUpdate, session: Session = Depends(get_session)) -> Device:
    device = devices_service.update_device(session, device_id, data)
    extensions.emit("device_changed", session, device)
    return device


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: int, session: Session = Depends(get_session)) -> None:
    devices_service.delete_device(session, device_id)
