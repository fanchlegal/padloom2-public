from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from db import get_session
from models import ViewVersion
from schemas.view import ViewRead
from schemas.view_version import ViewVersionCreate, ViewVersionRead
from services import view_versions as service

router = APIRouter(prefix="/api/views/{view_id}/versions", tags=["view-versions"])


def _read(version: ViewVersion) -> ViewVersionRead:
    return ViewVersionRead(
        id=version.id,
        view_id=version.view_id,
        name=version.name,
        created_at=version.created_at,
        widget_count=len(version.data.get("widgets", [])),
    )


@router.get("", response_model=list[ViewVersionRead])
def list_versions(view_id: int, session: Session = Depends(get_session)) -> list[ViewVersionRead]:
    return [_read(v) for v in service.list_versions(session, view_id)]


@router.post("", response_model=ViewVersionRead, status_code=status.HTTP_201_CREATED)
def create_version(
    view_id: int, data: ViewVersionCreate, session: Session = Depends(get_session)
) -> ViewVersionRead:
    return _read(service.create_version(session, view_id, data.name.strip()))


@router.post("/{version_id}/restore", response_model=ViewRead)
def restore_version(view_id: int, version_id: int, session: Session = Depends(get_session)):
    return service.restore_version(session, view_id, version_id)


@router.delete("/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_version(view_id: int, version_id: int, session: Session = Depends(get_session)) -> None:
    service.delete_version(session, view_id, version_id)
