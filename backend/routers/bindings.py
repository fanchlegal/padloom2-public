from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from db import get_session
from models import Binding
from schemas.binding import BindingCreate, BindingRead, BindingUpdate
from services import bindings as bindings_service

router = APIRouter(prefix="/api/bindings", tags=["bindings"])


@router.get("", response_model=list[BindingRead])
def list_bindings(
    widget_id: int | None = None, kind: str | None = None, session: Session = Depends(get_session)
) -> list[Binding]:
    return bindings_service.list_bindings(session, widget_id, kind)


@router.post("", response_model=BindingRead, status_code=status.HTTP_201_CREATED)
def create_binding(data: BindingCreate, session: Session = Depends(get_session)) -> Binding:
    return bindings_service.create_binding(session, data)


@router.patch("/{binding_id}", response_model=BindingRead)
def update_binding(binding_id: int, data: BindingUpdate, session: Session = Depends(get_session)) -> Binding:
    return bindings_service.update_binding(session, binding_id, data)


@router.delete("/{binding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_binding(binding_id: int, session: Session = Depends(get_session)) -> None:
    bindings_service.delete_binding(session, binding_id)
