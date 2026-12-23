"""Ce qui projette une image ou une vidéo : à montrer avant de la supprimer.

Le pack Son fait de même pour ses fichiers (et sait en plus suivre un renommage, que cette page ne propose
pas). Recopié plutôt que partagé : un pack n'en importe pas un autre.
"""

from collections.abc import Iterator

from sqlmodel import Session, select

import entities
from models import BlockFlow, Entity, Project, View, ViewVersion, Widget
from services.archive_refs import references
from services.project_export import quoted_in

from . import files

_CODE = {"code", "init_script"}


def _count(data: object, file_id: str) -> tuple[int, bool]:
    """(blocs qui le projettent, un script écrit son nom), en profondeur dans un flow, une séquence ou une
    version de vue."""
    blocks, named = 0, False
    values: list = data if isinstance(data, list) else []
    if isinstance(data, dict):
        values = list(data.values())
        for key in ("data", "config"):
            kind, config = data.get("type"), data.get(key)
            if isinstance(kind, str) and isinstance(config, dict):
                found = references(kind, config)
                blocks += any(table == files.STORE and file_id in map(str, v) for table, _, _, v in found)
        named = any(isinstance(data.get(key), str) and file_id in quoted_in(data[key]) for key in _CODE)
    for value in values:
        more, also = _count(value, file_id)
        blocks, named = blocks + more, named or also
    return blocks, named


def _rows(session: Session) -> Iterator[tuple[object, str]]:
    projects = {p.id: p.name for p in session.exec(select(Project)).all()}
    views = {}
    for view in session.exec(select(View)).all():
        name = projects.get(view.project_id)
        where = f"Modèle « {view.name} »" if view.is_template else f"Projet « {name} », vue « {view.name} »"
        views[view.id] = where
        yield {"code": view.init_script}, f"{where} → script de démarrage"
    for flow, widget in session.exec(select(BlockFlow, Widget).join(Widget)).all():
        name = (widget.style or {}).get("label") or widget.kind
        yield flow.graph_data, f"{views.get(widget.view_id)} → {name} (#{widget.local_no})"
    labels = {m["kind"]: m["label"] for m in entities.meta()}
    for entity in session.exec(select(Entity)).all():
        kind = labels.get(entity.kind, entity.kind)
        yield entity.data, f"Projet « {projects.get(entity.project_id)} », {kind} → {entity.name}"
    for version in session.exec(select(ViewVersion)).all():
        yield version.data, f"{views.get(version.view_id)}, version gardée « {version.name} »"


def find(session: Session, name: str) -> dict:
    file_id = f"{files.FOLDER}/{name}"
    blocks, places, scripts = 0, [], []
    for data, where in _rows(session):
        count, named = _count(data, file_id)
        blocks += count
        if count:
            places.append(f"{where} ({count} blocs)" if count > 1 else where)
        if named:
            scripts.append(where)
    return {"blocks": blocks, "places": places, "scripts": scripts}
