from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import guard

router = APIRouter(prefix=guard.PATH, tags=["verrou"])


class LockState(BaseModel):
    verrouille: bool


@router.get("", response_model=LockState)
def read_lock() -> LockState:
    return LockState(verrouille=guard.is_locked())


@router.put("", response_model=LockState)
def write_lock(body: LockState) -> LockState:
    try:
        guard.set_locked(body.verrouille)
    except OSError as exc:
        done = "Verrouillé" if body.verrouille else "Déverrouillé"
        raise HTTPException(
            status_code=507,
            detail=f"{done}, mais seulement jusqu'au prochain redémarrage : {exc.strerror or exc}",
        )
    return read_lock()
