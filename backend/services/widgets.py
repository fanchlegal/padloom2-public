from sqlmodel import Session, select

from errors import NotFoundError
from models import Widget
from schemas.widget import WidgetCreate, WidgetUpdate
from services.views import get_view


def list_widgets(session: Session, view_id: int | None = None) -> list[Widget]:
    statement = select(Widget)
    if view_id is not None:
        statement = statement.where(Widget.view_id == view_id)
    return list(session.exec(statement).all())


def get_widget(session: Session, widget_id: int) -> Widget:
    widget = session.get(Widget, widget_id)
    if widget is None:
        raise NotFoundError("Widget", widget_id)
    return widget


def _next_local_no(session: Session, view_id: int) -> int:
    """1er widget de la vue = 1, jamais réassigné ensuite (cf. Widget.local_no) —
    calculé sur le max existant, pas juste `len(widgets)`, pour ne jamais réutiliser
    un numéro déjà attribué à un widget entre-temps supprimé."""
    current_max = session.exec(
        select(Widget.local_no).where(Widget.view_id == view_id).order_by(Widget.local_no.desc())
    ).first()
    return (current_max or 0) + 1


def create_widget(session: Session, data: WidgetCreate) -> Widget:
    get_view(session, data.view_id)  # 404 propre si la vue n'existe pas
    values = data.model_dump(exclude={"local_no"})
    taken = set(session.exec(select(Widget.local_no).where(Widget.view_id == data.view_id)).all())
    local_no = data.local_no if data.local_no and data.local_no not in taken else _next_local_no(session, data.view_id)
    widget = Widget(**values, local_no=local_no)
    session.add(widget)
    session.commit()
    session.refresh(widget)
    return widget


def update_widget(session: Session, widget_id: int, data: WidgetUpdate) -> Widget:
    widget = get_widget(session, widget_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(widget, field, value)
    session.add(widget)
    session.commit()
    session.refresh(widget)
    return widget


def delete_widget(session: Session, widget_id: int) -> None:
    widget = get_widget(session, widget_id)
    session.delete(widget)
    session.commit()
