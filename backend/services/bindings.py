"""CRUD des déclencheurs externes d'un widget. Le noyau ne valide pas `config` : sa forme
appartient au pack qui a déclaré le `kind` (cf. models/binding.py)."""

from sqlmodel import Session, select

from errors import NotFoundError
from models import Binding
from schemas.binding import BindingCreate, BindingUpdate
from services.widgets import get_widget


def list_bindings(session: Session, widget_id: int | None = None, kind: str | None = None) -> list[Binding]:
    query = select(Binding)
    if widget_id is not None:
        query = query.where(Binding.widget_id == widget_id)
    if kind is not None:
        query = query.where(Binding.kind == kind)
    return list(session.exec(query).all())


def get_binding(session: Session, binding_id: int) -> Binding:
    binding = session.get(Binding, binding_id)
    if binding is None:
        raise NotFoundError("Binding", binding_id)
    return binding


def create_binding(session: Session, data: BindingCreate) -> Binding:
    get_widget(session, data.widget_id)  # 404 propre si le widget n'existe pas
    binding = Binding(**data.model_dump())
    session.add(binding)
    session.commit()
    session.refresh(binding)
    return binding


def update_binding(session: Session, binding_id: int, data: BindingUpdate) -> Binding:
    binding = get_binding(session, binding_id)
    changes = data.model_dump(exclude_unset=True)
    if "config" in changes:
        binding.config = changes["config"]
    session.add(binding)
    session.commit()
    session.refresh(binding)
    return binding


def delete_binding(session: Session, binding_id: int) -> None:
    session.delete(get_binding(session, binding_id))
    session.commit()
