"""Import d'une archive de projet (cf. `project_export.py`, DEC-69) : crée TOUJOURS un nouveau projet,
jamais d'écrasement. Tout ou rien : une archive incohérente ne laisse rien en base."""

import ast
import difflib
import hashlib
import os
import zipfile
from pathlib import PurePosixPath
from typing import BinaryIO

from pydantic import ValidationError
from sqlmodel import Session, select

from blocks import library
import entities as entity_kinds
from errors import InvalidArchiveError
import extensions
from models import Binding, BlockFlow, Device, Entity, Project, View, Widget
from models.view import CanvasMode
from schemas.project_archive import FORMAT_VERSION, BlockOffer, PortIssue, ProjectArchive, ProjectImportResult
from services.archive_refs import remap_config, remap_ids_deep, warn_view_script
from services.block_library import _KIND_RE
from services.project_export import quoted_in, scripts_in

_MAX_ARCHIVE_BYTES = int(os.environ.get("MAX_IMPORT_MB", "2000")) * 1024 * 1024



def _unique_name(session: Session, name: str) -> str:
    taken = set(session.exec(select(Project.name)).all())
    if name not in taken:
        return name
    n = 1
    while (candidate := f"{name} (import{'' if n == 1 else f' {n}'})") in taken:
        n += 1
    return candidate


def _safe_file_name(name: str) -> PurePosixPath:
    """Un nom d'archive ne doit jamais pouvoir écrire hors du dossier de destination. L'extension
    n'est pas vérifiée ici : le noyau ne sait pas quels formats un pack accepte — c'est le
    confinement du chemin qui protège, pas la liste d'extensions."""
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.name:
        raise InvalidArchiveError(f"Nom de fichier refusé : « {name} »")
    return path


def _read_archive(zf: zipfile.ZipFile) -> ProjectArchive:
    if sum(info.file_size for info in zf.infolist()) > _MAX_ARCHIVE_BYTES:
        raise InvalidArchiveError("Archive trop volumineuse")
    if "project.json" not in zf.namelist():
        raise InvalidArchiveError("Ce fichier n'est pas un export de projet padloom2 (project.json absent)")
    try:
        archive = ProjectArchive.model_validate_json(zf.read("project.json"))
    except ValidationError as exc:
        raise InvalidArchiveError(f"project.json illisible : {exc.errors()[0]['msg']}") from exc
    if archive.format_version > FORMAT_VERSION:
        raise InvalidArchiveError(
            f"Archive en version {archive.format_version} : cette installation lit jusqu'à la version {FORMAT_VERSION}"
        )
    return archive


def _copy_files(zf: zipfile.ZipFile, archive: ProjectArchive, warn) -> dict[str, str]:
    """Copie les fichiers de l'archive dans le magasin déclaré par le pack qui les utilise
    (`extensions.register_file_store`). Un fichier déjà là et identique est réutilisé ; s'il
    diffère, le nouveau prend un autre nom (jamais d'écrasement) et les références suivent."""
    stores = list(extensions.file_stores().values())
    if not stores and archive.audio:
        warn("L'archive contient des fichiers, mais aucun pack installé ne sait où les ranger")
        return {}
    destination = stores[0] if stores else None
    mapping: dict[str, str] = {}
    for name in archive.audio:
        relative = _safe_file_name(name)
        try:
            data = zf.read(f"audio/{name}")
        except KeyError:
            warn(f"Fichier audio « {name} » annoncé mais absent de l'archive")
            continue
        target = destination / relative
        if target.exists() and target.read_bytes() != data:
            relative = relative.with_name(f"{relative.stem}-{hashlib.sha256(data).hexdigest()[:8]}{relative.suffix}")
            target = destination / relative
        if not target.resolve().is_relative_to(destination.resolve()):
            raise InvalidArchiveError(f"Nom de fichier refusé : « {name} »")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        mapping[name] = str(relative)
        if str(relative) != name:
            warn(f"Fichier audio « {name} » existait déjà avec un contenu différent : importé sous « {relative} »")
    return mapping


def _warn_scripts_naming(renamed: dict[str, str], archive: ProjectArchive, warn) -> None:
    """Un fichier importé sous un autre nom : les blocs suivent, pas un script qui écrit l'ancien. Sans ce
    message, il jouerait le fichier qui portait déjà ce nom ici."""
    labels = {m["kind"]: m["label"] for m in entity_kinds.meta()}
    places: list[tuple[str, list[str]]] = []
    for v in archive.views:
        places.append((f"vue « {v.name} » → script de démarrage", [v.init_script or ""]))
        for w in v.widgets:
            name = w.style.get("label") or w.kind
            places.append((f"vue « {v.name} » → {name} (#{w.local_no})", list(scripts_in(w.flow))))
    for e in archive.entities:
        places.append((f"{labels.get(e.kind, e.kind)} → {e.name}", list(scripts_in(e.data))))
    named = [(where, set().union(*map(quoted_in, codes))) for where, codes in places]
    for old, new in renamed.items():
        if found := [where for where, texts in named if old in texts]:
            warn(f"Un script écrit encore « {old} » au lieu de « {new} », à corriger à la main : {' ; '.join(found)}")


def _static_meta(source: str) -> dict | None:
    """`BLOCK = {...}` lu SANS exécuter le code (le bloc n'est pas encore accepté) ; None si ce n'est
    pas un littéral."""
    try:
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "BLOCK" for t in node.targets):
                meta = ast.literal_eval(node.value)
                return meta if isinstance(meta, dict) and isinstance(meta.get("fields", []), list) else None
    except (SyntaxError, ValueError):
        pass
    return None


def _block_offers(archive: ProjectArchive, warn) -> tuple[list[BlockOffer], dict[str, dict]]:
    """Blocs perso de l'archive : jamais installés ici (c'est du code, l'opérateur confirme), seulement
    proposés. Renvoie aussi leurs métadonnées lues statiquement, pour réécrire les références de leurs champs."""
    offers: list[BlockOffer] = []
    metas: dict[str, dict] = {}
    for block in archive.blocks:
        if not _KIND_RE.match(block.kind):
            warn(f"Bloc « {block.kind} » ignoré : nom invalide")
            continue
        if library.get_meta(block.kind) is not None:
            same = library.read_source(block.kind).strip() == block.source.strip()
            offers.append(BlockOffer(kind=block.kind, status="identical" if same else "different"))
            if not same:
                warn(f"Bloc « {block.kind} » : ce projet en apporte une version différente de celle installée ici, la tienne est gardée (à comparer dans la page Blocs)")
            continue
        offers.append(BlockOffer(kind=block.kind, status="missing", source=block.source))
        meta = _static_meta(block.source)
        if meta is None:
            warn(f"Bloc « {block.kind} » : ses champs n'ont pas pu être lus dans le code, les références qu'il contient ne sont pas réécrites")
        else:
            metas[block.kind] = meta
    return offers, metas


def _port_issues(devices: list[Device]) -> list[PortIssue]:
    """Périphériques (déjà créés) dont le port est introuvable ici, avec les ports disponibles.

    Générique : chaque pack a déclaré, pour ses kinds qui visent un port de la machine, quelle
    clé de config le porte et comment lister ce qui existe (cf. `extensions.register_device_kind`).
    Le noyau ne connaît ni MIDI ni USB."""
    issues = []
    for device in devices:
        kind = device.kind
        ports = extensions.device_ports(kind)
        if ports is None:
            continue
        key, available = ports
        missing = device.config.get(key)
        if missing in available:
            continue
        close = difflib.get_close_matches(str(missing), available, n=1, cutoff=0.6)
        # Un seul port disponible et un seul manquant : le remplaçant est évident.
        suggestion = close[0] if close else (available[0] if len(available) == 1 else None)
        issues.append(
            PortIssue(
                device_id=device.id, device_name=device.name, kind=kind, config_key=key, config=device.config,
                missing=str(missing), candidates=available, suggestion=suggestion,
            )
        )
    return issues


def _announce_devices(session: Session, devices: list[Device]) -> None:
    """Prévient les packs des Devices importés : celui qui reconnaît un kind y réagit (rouvrir
    une écoute sur un port MIDI, par exemple). Sans ça, un contrôleur importé resterait muet
    jusqu'au prochain redémarrage."""
    for device in devices:
        extensions.emit("device_changed", session, device)


def import_project(session: Session, upload: BinaryIO) -> ProjectImportResult:
    warnings: list[str] = []
    try:
        zf = zipfile.ZipFile(upload)
    except zipfile.BadZipFile as exc:
        raise InvalidArchiveError("Ce fichier n'est pas une archive zip") from exc
    with zf:
        archive = _read_archive(zf)
        try:
            return _build(session, zf, archive, warnings)
        except InvalidArchiveError:
            session.rollback()
            raise
        except (ValueError, KeyError, TypeError) as exc:
            session.rollback()
            raise InvalidArchiveError(f"Archive incohérente : {exc}") from exc


def _build(session: Session, zf: zipfile.ZipFile, archive: ProjectArchive, warnings: list[str]) -> ProjectImportResult:
    warn = warnings.append
    # Une entrée par sorte d'objet, les `kind` d'entité inclus — `maps["fixture"]`,
    # `maps["scene"]`... — remplie au fil des créations, puis utilisée pour réécrire les
    # références. Rien à énumérer : les kinds viennent de l'archive.
    maps: dict[str, dict] = {k: {} for k in ("device", "view", "widget", "files")}
    project = Project(name=_unique_name(session, archive.project.name))
    session.add(project)
    session.flush()

    def create(kind: str, pairs: list[tuple[int, object]]) -> None:
        session.add_all(obj for _, obj in pairs)
        session.flush()
        maps[kind] = {old: obj.id for old, obj in pairs}

    devices = [(d.id, Device(name=d.name, kind=d.kind, config=d.config, project_id=project.id)) for d in archive.devices]
    create("device", devices)

    # Toutes les entités d'un coup, quelle que soit leur sorte : l'import ne sait pas ce qu'est
    # un projecteur. Leur `data` est réécrit en deuxième passe, quand tout existe.
    entities: dict[str, list[tuple[int, Entity]]] = {}
    for e in archive.entities:
        entities.setdefault(e.kind, []).append(
            (e.id, Entity(kind=e.kind, name=e.name, project_id=project.id, data=dict(e.data)))
        )
    for kind, pairs in entities.items():
        create(kind, pairs)

    views, widgets, widget_pairs = [], [], []
    for v in archive.views:
        view = View(
            name=v.name, description=v.description, canvas_mode=CanvasMode(v.canvas_mode), canvas_config=v.canvas_config,
            project_id=project.id, is_template=False, init_script=v.init_script,
        )
        views.append((v.id, view))
    create("view", views)
    for v, (_, view) in zip(archive.views, views):
        warn_view_script(v.init_script, v.name, warn)
        for w in v.widgets:
            obj = Widget(view_id=view.id, local_no=w.local_no, kind=w.kind, layout=w.layout, style=w.style)
            widgets.append((w.id, obj))
            widget_pairs.append((w, obj))
    create("widget", widgets)

    maps["files"] = _copy_files(zf, archive, warn)
    _warn_scripts_naming({old: new for old, new in maps["files"].items() if old != new}, archive, warn)
    offers, extra_meta = _block_offers(archive, warn)

    # Deuxième passe : tout existe, on peut réécrire les références.
    for kind, pairs in entities.items():
        for _, entity in pairs:
            data = dict(entity.data)
            # Les blocs d'une séquence portent une config de bloc : elle se réécrit d'après les
            # champs DÉCLARÉS du bloc (`remap_config`, qui sait aussi remapper un fichier audio),
            # pas par la passe générique — sinon un `scene_id` serait remappé deux fois, la
            # seconde depuis un id déjà neuf, et finirait vidé.
            blocks_payload = data.pop("blocks", None) if kind == "sequence" else None
            data = remap_ids_deep(data, maps, warn)
            if blocks_payload is not None:
                data["blocks"] = [
                    {**b, "config": remap_config(b.get("type", ""), b.get("config", {}), maps, warn, extra_meta)}
                    for b in blocks_payload
                ]
            entity.data = data
    for w, obj in widget_pairs:
        label = w.style.get("label") or w.kind
        obj.style = remap_ids_deep(dict(w.style), maps, warn)
        for binding in w.bindings:
            config = dict(binding.config)
            if config.get("device_id") is not None:
                new_device = maps["device"].get(config["device_id"])
                if new_device is None:
                    warn(
                        f"Widget « {label} » : déclencheur {binding.kind} vers un périphérique "
                        "absent de l'archive, retiré"
                    )
                    continue
                config["device_id"] = new_device
            session.add(Binding(widget_id=obj.id, kind=binding.kind, config=config))
        if w.flow is not None:
            nodes = [{**n, "data": remap_config(n.get("type", ""), n.get("data", {}), maps, warn, extra_meta)} for n in w.flow.get("nodes", [])]
            session.add(BlockFlow(widget_id=obj.id, graph_data={**w.flow, "nodes": nodes}))
    session.commit()
    _announce_devices(session, [d for _, d in devices])

    counts = {
        "peripheriques": len(archive.devices),
        **{kind: len(pairs) for kind, pairs in entities.items()},
        "vues": len(views), "widgets": len(widgets), "sons": len(maps["files"]),
    }
    return ProjectImportResult(
        project_id=project.id, name=project.name, counts=counts, warnings=warnings, ports=_port_issues([d for _, d in devices]), blocks=offers,
    )
