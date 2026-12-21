from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from db import get_session
from models import View
from schemas.view import (
    ViewCreate,
    ViewDuplicateRequest,
    ViewDuplicateResponse,
    ViewRead,
    ViewSummary,
    ViewUpdate,
)
from services import views as views_service

router = APIRouter(prefix="/api/views", tags=["views"])


@router.get("", response_model=list[ViewSummary])
def list_views(
    project_id: int, is_template: bool = False, session: Session = Depends(get_session)
) -> list[View]:
    return views_service.list_views(session, project_id, is_template)


@router.post("", response_model=ViewRead, status_code=status.HTTP_201_CREATED)
def create_view(data: ViewCreate, session: Session = Depends(get_session)) -> View:
    return views_service.create_view(session, data)


@router.get("/{view_id}", response_model=ViewRead)
def get_view(view_id: int, session: Session = Depends(get_session)) -> View:
    return views_service.get_view(session, view_id)


@router.patch("/{view_id}", response_model=ViewRead)
def update_view(view_id: int, data: ViewUpdate, session: Session = Depends(get_session)) -> View:
    return views_service.update_view(session, view_id, data)


@router.delete("/{view_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_view(view_id: int, session: Session = Depends(get_session)) -> None:
    views_service.delete_view(session, view_id)


@router.post(
    "/{view_id}/duplicate", response_model=ViewDuplicateResponse, status_code=status.HTTP_201_CREATED
)
def duplicate_view(
    view_id: int, data: ViewDuplicateRequest, session: Session = Depends(get_session)
) -> ViewDuplicateResponse:
    view, warnings = views_service.duplicate_view(session, view_id, data.name, data.project_id)
    return ViewDuplicateResponse(view=view, warnings=warnings)
