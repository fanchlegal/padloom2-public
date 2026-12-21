"""Lancer une macro. Son CRUD, lui, passe par `/api/entities/macro` comme n'importe quel type
d'entité — il n'y a rien de spécifique à écrire pour créer, renommer ou éditer une macro."""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from db import get_session
from schemas.macro import MacroRunResult
from services import macros as macros_service

router = APIRouter(prefix="/api/macros", tags=["macros"])


@router.post("/{macro_id}/run", response_model=MacroRunResult)
async def run_macro(macro_id: int, session: Session = Depends(get_session)) -> dict:
    return await macros_service.run_macro(session, macro_id)
