"""Routes propres à ce pack : appairer un bridge (appui sur son bouton physique) et parcourir
ses lampes, pour la page de déclaration (`pages/lights/Page.svelte`).
"""

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from db import get_session
from models import Device

from . import transport as hue
from .transport import HueLinkButtonError

router = APIRouter(prefix="/api/hue", tags=["hue"])


@router.post("/pair")
async def pair(host: str) -> dict:
    try:
        username = await hue.pair(host)
    except HueLinkButtonError as exc:
        raise HTTPException(status_code=428, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Bridge injoignable : {exc}")
    return {"username": username}


@router.get("/devices/{device_id}/lights")
async def list_bridge_lights(device_id: int, session: Session = Depends(get_session)) -> list[dict]:
    device = session.get(Device, device_id)
    if device is None or device.kind != "hue_bridge":
        raise HTTPException(status_code=400, detail="Ce device n'est pas un bridge Hue")
    try:
        return await hue.list_lights(device.config["host"], device.config["username"])
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Bridge injoignable : {exc}")
