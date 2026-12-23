"""La vérification elle-même. Elle lit et n'envoie rien : ni flow déclenché, ni octet vers un appareil."""

import re
from collections.abc import Iterator
from pathlib import Path

from sqlmodel import Session, select

import entities
import extensions
from blocks import library
from blocks.registry import BLOCK_HANDLERS
from models import Device, Entity, View, Widget
from services.archive_refs import DEEP_ID_FIELDS, FIELD_MAPS
from services.projects import get_project

_ENTRIES = {"trigger", "call_entry"}
_EMPTY = (None, "", [])

Place = tuple[str, str]  # (où, adresse de la page qui corrige)


class Report:
    """Ce qu'une vérification a trouvé. Passé aux autres packs par l'événement `show_check`."""

    def __init__(self, session: Session, project_id: int) -> None:
        self.session = session
        self.project_id = project_id
        self.views = list(
            session.exec(
                select(View).where(View.project_id == project_id, View.is_template == False)  # noqa: E712
            ).all()
        )
        # Les (type, réglages) des blocs qui peuvent tourner, scripts de démarrage des vues compris.
        self.blocks: list[tuple[str, dict]] = []
        self.problems: list[dict] = []
        self.unknowns: list[dict] = []
        self.oks: list[str] = []

    def problem(self, text: str, place: Place) -> None:
        found = {"texte": text, "lieu": place[0], "lien": place[1]}
        if found not in self.problems:
            self.problems.append(found)

    def unknown(self, text: str, place: Place) -> None:
        self.unknowns.append({"texte": text, "lieu": place[0], "lien": place[1]})

    def ok(self, text: str) -> None:
        self.oks.append(text)

    def place(self, view: View, widget: Widget) -> Place:
        name = widget.style.get("label") or widget.kind
        return f"Vue « {view.name} » → {name} (#{widget.local_no})", f"/views/{view.id}?widget={widget.id}"


def _reachable(graph: dict) -> list[dict]:
    """Les blocs reliés à une entrée du flow. Un bloc posé là sans fil ne tourne jamais : le signaler
    ferait une fausse alerte."""
    nodes = {n["id"]: n for n in graph.get("nodes", [])}
    todo = [i for i, n in nodes.items() if n.get("type") in _ENTRIES]
    seen: set[str] = set()
    while todo:
        current = todo.pop()
        if current in seen or current not in nodes:
            continue
        seen.add(current)
        todo += [e["target"] for e in graph.get("edges", []) if e["source"] == current]
    return [n for i, n in nodes.items() if i in seen]


def _is_block(node: dict) -> bool:
    # Reconnu à sa forme, comme à l'export d'un projet : une séquence en contient dans sa timeline.
    return isinstance(node.get("type"), str) and isinstance(node.get("config"), dict)


def _nested_blocks(data: object) -> Iterator[dict]:
    if isinstance(data, list):
        for item in data:
            yield from _nested_blocks(item)
    elif isinstance(data, dict):
        if _is_block(data):
            yield data
        for value in data.values():
            yield from _nested_blocks(value)


def _nested_ids(data: object) -> Iterator[tuple[str, object]]:
    """(type d'objet, identifiant) rangés hors d'un champ de bloc : le périphérique d'un projecteur,
    ceux des canaux d'une mémoire, l'objet montré par un widget."""
    if isinstance(data, list):
        for item in data:
            yield from _nested_ids(item)
    elif isinstance(data, dict) and not _is_block(data):
        for key, value in data.items():
            if key in DEEP_ID_FIELDS:
                for one in value if isinstance(value, list) else [value]:
                    yield DEEP_ID_FIELDS[key], one
            else:
                yield from _nested_ids(value)


class _Checker:
    def __init__(self, report: Report) -> None:
        self.report = report
        self.labels = {m["kind"]: m["label"] for m in entities.meta()}
        self.stores = extensions.file_stores()
        self.files: set[str] = set()
        self._rows: dict[str, list[dict]] = {}

    def rows(self, kind: str) -> list[dict]:
        if kind not in self._rows:
            known = kind in self.labels
            self._rows[kind] = (
                entities.list_entities(self.report.session, kind, self.report.project_id) if known else []
            )
        return self._rows[kind]

    def block(self, kind: str, config: dict, place: Place) -> None:
        if kind in _ENTRIES:
            return
        self.report.blocks.append((kind, config))
        meta = library.get_meta(kind)
        if meta is None:
            if kind not in BLOCK_HANDLERS:
                self.report.problem(f"Le bloc « {kind} » n'existe pas sur cet ordinateur, ou ne se charge pas", place)
            return
        for field in meta.get("fields", []):
            self._field(meta.get("label", kind), field, config, place)

    def _field(self, block: str, field: dict, config: dict, place: Place) -> None:
        is_file = field["type"] in FIELD_MAPS
        if (field["type"] != "ref" and not is_file) or field.get("creatable"):
            return
        shown = field.get("show_if")
        if shown and config.get(shown["field"]) != shown["equals"]:
            return
        value = config.get(field["key"], field.get("default"))
        name = f"{block} : « {field.get('label', field['key'])} »"
        if value in _EMPTY:
            # Convention des blocs : une aide qui commence par « Vide » dit ce que fait un champ vide.
            if not str(field.get("hint") or "").startswith("Vide"):
                self.report.problem(f"{name} n'est pas choisi", place)
            return
        kind = FIELD_MAPS[field["type"]] if is_file else field.get("entity") or ""
        filters = field.get("filter") or {}
        for one in value if isinstance(value, list) else [value]:
            if kind in self.stores:
                if not (self.stores[kind] / str(one)).is_file():
                    self.report.problem(f"{block} : le fichier « {one} » est introuvable", place)
                    continue
                self.files.add(str(one))
                if is_file:
                    continue
            # Le filtre compte : la base peut redonner le numéro d'un objet supprimé à un autre.
            if not any(
                str(row["id"]) == str(one) and all(row.get(k) in allowed for k, allowed in filters.items())
                for row in self.rows(kind)
            ):
                self.report.problem(
                    f"{block} : le fichier « {one} » n'est pas lisible"
                    if kind in self.stores
                    else f"{name} désigne un objet supprimé",
                    place,
                )

    def ids(self, data: object, place: Place, required: bool) -> None:
        """`required` : un identifiant vide est aussi un problème (un projecteur sans périphérique).
        Pour un widget, vide veut souvent dire « le dernier utilisé »."""
        for kind, one in _nested_ids(data):
            name = self.labels.get(kind, kind)
            if one in _EMPTY:
                if required:
                    self.report.problem(f"Rien n'est choisi pour « {name} »", place)
            elif not any(str(row["id"]) == str(one) for row in self.rows(kind)):
                self.report.problem(f"Utilise un objet supprimé ({name})", place)


def _short(port: str) -> str:
    # macOS nomme « X In » et « X Out » les deux bouts d'un même appareil ; l'un ou l'autre a pu être
    # enregistré, un seul est listé.
    return re.sub(r" (In|Out)$", "", port)


def _devices(report: Report) -> None:
    for device in report.session.exec(select(Device).where(Device.project_id == report.project_id)).all():
        label = extensions.device_kinds().get(device.kind)
        place = (f"Périphériques → {device.name}", "/devices")
        if label is None:
            report.problem(f"Aucun pack installé ne connaît ce type de périphérique ({device.kind})", place)
            continue
        ports = extensions.device_ports(device.kind)
        if ports is None:  # pas de port sur cet ordinateur (réseau), ou liste illisible
            report.unknown(label, place)
            continue
        key, available = ports
        port = str(device.config.get(key) or "")
        if not port:
            report.problem(f"{label} : aucun port n'est choisi", place)
        elif _short(port) in map(_short, available) or (port.startswith("/") and Path(port).exists()):
            report.ok(f"{device.name} est branché ({port})")
        else:
            report.problem(f"{label} : « {port} » n'est pas branché", place)


def run(session: Session, project_id: int) -> Report:
    get_project(session, project_id)  # 404 si le projet n'existe pas
    report = Report(session, project_id)
    checker = _Checker(report)

    for view in report.views:
        if (view.init_script or "").strip():
            report.blocks.append(("script", {"code": view.init_script}))
        for widget in view.widgets:
            place = report.place(view, widget)
            # Un pad ne propose plus de choisir un objet, mais d'anciens pads en gardent le numéro : sans
            # effet, et des centaines de fausses alertes sur une vieille base.
            if widget.kind != "pad":
                checker.ids(widget.style, place, required=False)
            for binding in widget.bindings:
                checker.ids(binding.config, place, required=True)
            for node in _reachable(widget.block_flow.graph_data) if widget.block_flow else []:
                checker.block(node.get("type", ""), node.get("data") or {}, (place[0], f"/widgets/{widget.id}/blocks"))

    metas = {m["kind"]: m for m in entities.meta()}
    for entity in session.exec(select(Entity).where(Entity.project_id == project_id)).all():
        meta = metas.get(entity.kind)
        if meta is None:
            continue
        place = (f"{meta['label']} → {entity.name}", meta["page"] or "")
        for block in _nested_blocks(entity.data):
            checker.block(block["type"], block["config"], place)
        # Les autres (l'état interne d'un pack) ont leur propre façon de vivre avec un objet disparu.
        if meta["editable"]:
            checker.ids(entity.data, place, required=True)

    _devices(report)
    report.ok(f"Vues : {len(report.views)}, blocs regardés : {len(report.blocks)}")
    if checker.files:
        report.ok(f"Fichiers présents : {len(checker.files)}")
    extensions.emit("show_check", report)
    return report
