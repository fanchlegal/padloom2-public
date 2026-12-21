from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session

from db import get_session
from models import Widget
from schemas.widget import WidgetCreate, WidgetRead, WidgetUpdate
from services import widgets as widgets_service

router = APIRouter(prefix="/api/widgets", tags=["widgets"])


@router.get("", response_model=list[WidgetRead])
def list_widgets(
    view_id: int | None = Query(default=None),
    session: Session = Depends(get_session),
) -> list[Widget]:
    return widgets_service.list_widgets(session, view_id)


@router.post("", response_model=WidgetRead, status_code=status.HTTP_201_CREATED)
def create_widget(data: WidgetCreate, session: Session = Depends(get_session)) -> Widget:
    return widgets_service.create_widget(session, data)


@router.get("/{widget_id}", response_model=WidgetRead)
def get_widget(widget_id: int, session: Session = Depends(get_session)) -> Widget:
    return widgets_service.get_widget(session, widget_id)


@router.patch("/{widget_id}", response_model=WidgetRead)
def update_widget(
    widget_id: int, data: WidgetUpdate, session: Session = Depends(get_session)
) -> Widget:
    return widgets_service.update_widget(session, widget_id, data)


@router.delete("/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget(widget_id: int, session: Session = Depends(get_session)) -> None:
    widgets_service.delete_widget(session, widget_id)
