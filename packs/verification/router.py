from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from db import get_session

from . import check

router = APIRouter(prefix="/api/verification", tags=["verification"])


class Finding(BaseModel):
    texte: str
    lieu: str
    lien: str


class CheckOut(BaseModel):
    problemes: list[Finding]
    non_verifiables: list[Finding]
    verifies: list[str]


# `def` : dans un fil à part, l'essai de la sortie son ne retient ni un fondu ni un pad.
@router.get("/{project_id}", response_model=CheckOut)
def verify(project_id: int, session: Session = Depends(get_session)) -> dict:
    report = check.run(session, project_id)
    return {"problemes": report.problems, "non_verifiables": report.unknowns, "verifies": report.oks}
