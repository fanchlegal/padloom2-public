from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from db import get_session

from . import chronometre

router = APIRouter(prefix="/api/chronometre", tags=["chronometre"])


def _project_id(view_id: int, session: Session) -> int:
    # Import tardif : `services.views` charge le catalogue de blocs, donc ce pack, pas fini d'importer
    # quand le serveur démarre. En tête de fichier, tous les blocs du pack manquaient (BUG-103).
    from services.views import get_view

    return get_view(session, view_id).project_id


class ChronoState(BaseModel):
    en_marche: bool
    # Une durée, pas l'heure de départ : l'horloge de l'écran n'a pas à être à l'heure.
    secondes: float


@router.get("/{view_id}", response_model=ChronoState)
def read_chrono(view_id: int, session: Session = Depends(get_session)) -> ChronoState:
    running, elapsed = chronometre.read(_project_id(view_id, session))
    return ChronoState(en_marche=running, secondes=elapsed)


@router.post("/{view_id}/{action}", response_model=ChronoState)
def act_on_chrono(
    view_id: int, action: Literal["start", "stop", "reset"], session: Session = Depends(get_session)
) -> ChronoState:
    try:
        chronometre.act(_project_id(view_id, session), action)
    except OSError as exc:
        raise HTTPException(
            status_code=507,
            detail=f"C'est fait, mais padloom2 l'oubliera s'il redémarre : {exc.strerror or exc}",
        )
    return read_chrono(view_id, session)
