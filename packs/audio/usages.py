"""Qui joue ce fichier ? Et la suite quand on le renomme : le chemin est réécrit partout.

« Partout » : les pads de tous les projets, les séquences, les modèles de vue et les versions gardées
d'une vue. Un son, mais aussi une image ou une vidéo : elles vivent dans le même magasin de fichiers, et
c'est le TYPE d'un champ de bloc qui dit qu'il porte un chemin, jamais le pack qui l'a écrit.

Un script n'est pas réécrit : le nom peut y être un morceau de phrase ou servir à autre chose. Il est
signalé.
"""

import copy
import os
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path

from sqlmodel import Session, SQLModel, select

import entities
from models import BlockFlow, Entity, Project, View, ViewVersion, Widget
from services.archive_refs import references
from services.project_export import quoted_in

from . import files

_CODE = {"code", "init_script"}


def _absolute(name: str) -> Path:
    # Sous macOS, un même nom accentué peut être écrit de deux façons.
    return Path(unicodedata.normalize("NFC", files.resolve_audio_path(name)))


def _designates(value: object, target: Path) -> bool:
    """Ce texte désigne-t-il `target`, ou un fichier rangé dedans si c'est un dossier ?"""
    if not isinstance(value, str) or not value or "\0" in value:
        return False
    path = _absolute(value)
    return path == target or path.is_relative_to(target)


def _blocks(data: object) -> Iterator[tuple[str, dict]]:
    """Les (type, réglages) des blocs d'un flow (`data`), d'une séquence (`config`) ou d'une version de vue."""
    if isinstance(data, list):
        for item in data:
            yield from _blocks(item)
    elif isinstance(data, dict):
        for key in ("data", "config"):
            if isinstance(data.get("type"), str) and isinstance(data.get(key), dict):
                yield data["type"], data[key]
        for value in data.values():
            yield from _blocks(value)


def _codes(data: object) -> Iterator[str]:
    if isinstance(data, list):
        for item in data:
            yield from _codes(item)
    elif isinstance(data, dict):
        for key, value in data.items():
            if key in _CODE and isinstance(value, str):
                yield value
            else:
                yield from _codes(value)


def _rows(session: Session) -> Iterator[tuple[SQLModel, str, str]]:
    """(ligne, colonne JSON, où c'est) pour tout ce qui peut contenir un bloc ou un script."""
    projects = {p.id: p.name for p in session.exec(select(Project)).all()}
    views = {v.id: v for v in session.exec(select(View)).all()}

    def where(view: View) -> str:
        if view.is_template:
            return f"Modèle « {view.name} »"
        return f"Projet « {projects.get(view.project_id)} », vue « {view.name} »"

    for view in views.values():
        yield view, "init_script", f"{where(view)} → script de démarrage"
    for flow, widget in session.exec(select(BlockFlow, Widget).join(Widget)).all():
        if widget.view_id not in views:
            continue
        name = (widget.style or {}).get("label") or widget.kind
        yield flow, "graph_data", f"{where(views[widget.view_id])} → {name} (#{widget.local_no})"
    labels = {m["kind"]: m["label"] for m in entities.meta()}
    for entity in session.exec(select(Entity)).all():
        place = f"Projet « {projects.get(entity.project_id)} », {labels.get(entity.kind, entity.kind)}"
        yield entity, "data", f"{place} → {entity.name}"
    for version in session.exec(select(ViewVersion)).all():
        if version.view_id not in views:
            continue
        yield version, "data", f"{where(views[version.view_id])}, version gardée « {version.name} »"


def _files_of(kind: str, config: dict, target: Path) -> list[tuple[str, bool, list]]:
    """(champ, multiple, valeurs) des champs de ce bloc qui désignent `target`."""
    return [
        (key, multi, values)
        for table, key, multi, values in references(kind, config)
        if table == "files" and any(_designates(v, target) for v in values)
    ]


def find(session: Session, target: Path, edit: Callable[[str], str] | None = None) -> dict:
    """Où `target` (fichier ou dossier, chemin complet) est joué, et les scripts qui le nomment. Avec
    `edit`, réécrit chaque chemin trouvé dans un bloc ; reste à `commit`."""
    target = Path(unicodedata.normalize("NFC", str(target)))
    places: Counter[str] = Counter()
    scripts: list[str] = []
    for row, column, where in _rows(session):
        data = getattr(row, column)
        codes = [data or ""] if column == "init_script" else _codes(data)
        if any(_designates(text, target) for code in codes for text in quoted_in(code)):
            scripts.append(where)
        used = sum(1 for kind, config in _blocks(data) if _files_of(kind, config, target))
        if not used:
            continue
        places[where] += used
        if edit is not None:
            # Une copie : SQLAlchemy ne voit pas un changement fait dans un JSON déjà chargé.
            data = copy.deepcopy(data)
            for kind, config in _blocks(data):
                for key, multi, values in _files_of(kind, config, target):
                    values = [edit(v) if _designates(v, target) else v for v in values]
                    config[key] = values if multi else values[0]
            setattr(row, column, data)
            session.add(row)
    return {
        "blocks": places.total(),
        "places": [f"{place} ({n} blocs)" if n > 1 else place for place, n in places.items()],
        "scripts": scripts,
    }


def follow(session: Session, old: Path, new: Path) -> dict:
    """Après un renommage ou un déplacement : tous les blocs suivent. Un chemin écrit en entier le reste."""

    def edit(value: str) -> str:
        inside = Path(files.resolve_audio_path(value)).parts[len(old.parts) :]
        path = new.joinpath(*inside)
        return str(path) if os.path.isabs(value) else str(path.relative_to(files.AUDIO_FILES_DIR))

    return find(session, old, edit)
