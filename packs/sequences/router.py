from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from packs.sequences import engine as sequence_engine
from db import get_session
from packs.sequences.schemas import (
    SequenceCreate,
    SequencePlay,
    SequenceRead,
    SequenceSeek,
    SequenceStatus,
    SequenceUpdate,
)
from packs.sequences import service as sequences_service

router = APIRouter(prefix="/api/sequences", tags=["sequences"])


@router.get("", response_model=list[SequenceRead])
def list_sequences(project_id: int, session: Session = Depends(get_session)) -> list:
    return sequences_service.list_sequences(session, project_id)


@router.post("", response_model=SequenceRead, status_code=status.HTTP_201_CREATED)
def create_sequence(data: SequenceCreate, session: Session = Depends(get_session)) -> object:
    return sequences_service.create_sequence(session, data)


@router.get("/{sequence_id}", response_model=SequenceRead)
def get_sequence(sequence_id: int, session: Session = Depends(get_session)) -> object:
    return sequences_service.get_sequence(session, sequence_id)


@router.patch("/{sequence_id}", response_model=SequenceRead)
def update_sequence(sequence_id: int, data: SequenceUpdate, session: Session = Depends(get_session)) -> object:
    return sequences_service.update_sequence(session, sequence_id, data)


@router.post("/{sequence_id}/duplicate", response_model=SequenceRead, status_code=status.HTTP_201_CREATED)
def duplicate_sequence(sequence_id: int, session: Session = Depends(get_session)) -> object:
    return sequences_service.duplicate_sequence(session, sequence_id)


@router.delete("/{sequence_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sequence(sequence_id: int, session: Session = Depends(get_session)) -> None:
    await sequence_engine.stop(sequence_id)
    sequences_service.delete_sequence(session, sequence_id)


# Les routes de contrôle sont async : le moteur planifie sur l'event loop (call_at), pas dans le
# thread de pool où FastAPI exécute les routes synchrones.
@router.post("/{sequence_id}/play", response_model=SequenceStatus)
async def play_sequence(
    sequence_id: int, data: SequencePlay | None = None, session: Session = Depends(get_session)
) -> dict:
    data = data or SequencePlay()
    sequence = sequences_service.get_sequence(session, sequence_id)
    await sequence_engine.play(sequences_service.to_run_dict(sequence), loop=data.loop, from_pos=data.from_pos)
    return sequence_engine.status(sequence_id)


@router.post("/{sequence_id}/stop", status_code=status.HTTP_204_NO_CONTENT)
async def stop_sequence(sequence_id: int) -> None:
    await sequence_engine.stop(sequence_id)


@router.post("/{sequence_id}/pause", response_model=SequenceStatus)
async def pause_sequence(sequence_id: int) -> dict:
    await sequence_engine.pause(sequence_id)
    return sequence_engine.status(sequence_id)


@router.post("/{sequence_id}/resume", response_model=SequenceStatus)
async def resume_sequence(sequence_id: int) -> dict:
    await sequence_engine.resume(sequence_id)
    return sequence_engine.status(sequence_id)


@router.post("/{sequence_id}/seek", response_model=SequenceStatus)
async def seek_sequence(sequence_id: int, data: SequenceSeek) -> dict:
    await sequence_engine.seek(sequence_id, data.position)
    return sequence_engine.status(sequence_id)


@router.get("/{sequence_id}/status", response_model=SequenceStatus)
async def sequence_status(sequence_id: int) -> dict:
    return sequence_engine.status(sequence_id)
