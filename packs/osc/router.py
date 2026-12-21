import asyncio

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from packs.osc import input as osc_input

router = APIRouter(prefix="/api/osc", tags=["osc"])


class OscStatus(BaseModel):
    port: int | None  # port UDP d'écoute, None si l'entrée OSC est inactive


class OscLearned(BaseModel):
    address: str
    args: list


@router.get("/status", response_model=OscStatus)
def osc_status() -> OscStatus:
    return OscStatus(port=osc_input.listening_port())


@router.post("/learn", response_model=OscLearned)
async def osc_learn(timeout: float = 10.0) -> dict:
    """Attend le prochain message OSC reçu et renvoie son adresse (à recopier dans le Déclencheur)."""
    if osc_input.listening_port() is None:
        raise HTTPException(status_code=409, detail="L'entrée OSC est désactivée (OSC_IN_PORT=0 ou port occupé)")
    try:
        return await osc_input.learn(timeout=timeout)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=408, detail="Aucun message OSC reçu dans le délai imparti")
