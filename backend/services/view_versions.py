from sqlmodel import Session, select

from errors import NotFoundError
from models import Binding, BlockFlow, View, ViewVersion, Widget
from services.views import get_view


def _snapshot(view: View) -> dict:
    return {
        "canvas_config": view.canvas_config,
        "init_script": view.init_script,
        "widgets": [
            {
                "id": w.id,
                "local_no": w.local_no,
                "kind": w.kind,
                "layout": w.layout,
                "style": w.style,
                # Les déclencheurs externes font partie de la vue : restaurer une version sans
                # eux laisserait les pads physiques muets (cf. R3, qui remplace le champ unique
                # `midi_binding` par une liste).
                "bindings": [{"kind": b.kind, "config": b.config} for b in w.bindings],
                "graph_data": w.block_flow.graph_data if w.block_flow else None,
            }
            for w in view.widgets
        ],
    }


def _legacy_bindings(saved: dict) -> list[dict]:
    """Instantané pris avant R3 : un unique `midi_binding` sur le widget."""
    config = saved.get("midi_binding")
    return [{"kind": "midi", "config": config}] if config else []


def create_version(session: Session, view_id: int, name: str) -> ViewVersion:
    view = get_view(session, view_id)
    version = ViewVersion(view_id=view_id, name=name, data=_snapshot(view))
    session.add(version)
    session.commit()
    session.refresh(version)
    return version


def list_versions(session: Session, view_id: int) -> list[ViewVersion]:
    get_view(session, view_id)
    statement = select(ViewVersion).where(ViewVersion.view_id == view_id).order_by(ViewVersion.id.desc())
    return list(session.exec(statement).all())


def get_version(session: Session, view_id: int, version_id: int) -> ViewVersion:
    version = session.get(ViewVersion, version_id)
    if version is None or version.view_id != view_id:
        raise NotFoundError("Version", version_id)
    return version


def delete_version(session: Session, view_id: int, version_id: int) -> None:
    session.delete(get_version(session, view_id, version_id))
    session.commit()


def restore_version(session: Session, view_id: int, version_id: int) -> View:
    """Remet la Vue dans l'état de la version. L'état d'avant est d'abord gardé comme nouvelle version
    (on peut revenir en arrière). Les widgets qui existent encore gardent leur id (mises à jour sur
    place) ; ceux supprimés depuis sont recréés (nouvel id, même numéro local) ; ceux ajoutés depuis
    sont supprimés."""
    version = get_version(session, view_id, version_id)
    create_version(session, view_id, f"Avant restauration de « {version.name} »")
    view = get_view(session, view_id)
    data = version.data

    view.canvas_config = data["canvas_config"]
    view.init_script = data["init_script"]
    wanted = {w["id"]: w for w in data["widgets"]}
    existing = {w.id: w for w in view.widgets}
    for widget_id, widget in existing.items():
        if widget_id not in wanted:
            session.delete(widget)
    session.flush()

    for widget_id, saved in wanted.items():
        widget = existing.get(widget_id)
        if widget is None:
            widget = Widget(view_id=view_id, kind=saved["kind"])
        widget.local_no = saved["local_no"]
        widget.kind = saved["kind"]
        widget.layout = saved["layout"]
        widget.style = saved["style"]
        session.add(widget)
        session.flush()
        # Remplacés en bloc plutôt que fusionnés : une version est un état complet.
        # `.get` : les instantanés d'avant R3 portaient un `midi_binding` unique.
        for existing_binding in list(widget.bindings):
            session.delete(existing_binding)
        session.flush()
        for saved_binding in saved.get("bindings") or _legacy_bindings(saved):
            session.add(
                Binding(
                    widget_id=widget.id,
                    kind=saved_binding["kind"],
                    config=saved_binding["config"],
                )
            )
        graph = saved["graph_data"]
        if graph is not None:
            flow = widget.block_flow or BlockFlow(widget_id=widget.id)
            flow.graph_data = graph
            session.add(flow)
        elif widget.block_flow is not None:
            session.delete(widget.block_flow)

    session.add(view)
    session.commit()
    session.refresh(view)
    return view
