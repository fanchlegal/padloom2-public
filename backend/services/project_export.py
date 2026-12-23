"""Export d'un projet en archive zip : `project.json` + les fichiers qu'il utilise (`audio/...`).
Cf. DEC-69."""

import ast
import os
import subprocess
import tempfile
import warnings as python_warnings
import zipfile
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from sqlmodel import Session, select

from blocks import library
from models import Device, Entity, View
import extensions
from schemas.project_archive import (
    ArchiveBlock,
    ArchiveDevice,
    ArchiveBinding,
    ArchiveEntity,
    ArchiveProject,
    ArchiveView,
    ArchiveWidget,
    ProjectArchive,
)
import pack_loader
from services.archive_refs import references
from services.projects import get_project


def _shipped_blocks() -> set[str] | None:
    """Noms de fichiers des blocs fournis avec l'application (suivis par git). Tout autre bloc est
    un bloc perso. None si git est indisponible : on considère alors tout comme perso (l'import ne
    réinstalle jamais ce qui est déjà identique, donc au pire un peu de bruit).

    Interrogé pack par pack depuis R4 : les blocs ne sont plus dans un dossier unique."""
    shipped: set[str] = set()
    for directory in pack_loader.block_dirs():
        try:
            out = subprocess.run(
                ["git", "ls-files", "--", "*.py"], cwd=directory, capture_output=True, text=True, timeout=5, check=True
            ).stdout
        except Exception:
            return None
        shipped |= set(out.split())
    return shipped


def _custom_blocks(kinds: set[str], warnings: list[str]) -> list[ArchiveBlock]:
    shipped = None if library.INSTALLED else _shipped_blocks()
    found = []
    for kind in sorted(kinds):
        meta = library.get_meta(kind)
        if meta is None:
            if kind not in ("trigger", "call_entry", ""):
                warnings.append(f"Bloc « {kind} » absent de la bibliothèque de cette machine : le projet le référence sans pouvoir l'exporter")
            continue
        if library.INSTALLED:  # paquet installé : perso = ce qui est dans le dossier de l'éditeur
            if library.path_for(kind).parent != library.DEFAULT_PACK_DIR:
                continue
        elif shipped is not None and meta["source_file"] in shipped:
            continue
        found.append(ArchiveBlock(kind=kind, source=library.read_source(kind)))
    return found


def _nested_block_configs(data) -> list[tuple[str, dict]]:
    """Les couples (type, config) trouvés en profondeur dans un blob : une liste d'objets qui
    ont à la fois `type` et `config` est une liste de blocs, quel que soit le pack qui l'a
    produite."""
    found: list[tuple[str, dict]] = []
    if isinstance(data, list):
        for item in data:
            found += _nested_block_configs(item)
    elif isinstance(data, dict):
        if isinstance(data.get("type"), str) and isinstance(data.get("config"), dict):
            found.append((data["type"], data["config"]))
        for value in data.values():
            found += _nested_block_configs(value)
    return found


def scripts_in(data) -> Iterator[str]:
    """Le code rangé en profondeur dans un blob : un bloc Script, d'un pad ou d'une séquence, ou une macro."""
    if isinstance(data, list):
        for item in data:
            yield from scripts_in(item)
    elif isinstance(data, dict):
        for key, value in data.items():
            if key == "code" and isinstance(value, str):
                yield value
            else:
                yield from scripts_in(value)


def quoted_in(code: str) -> set[str]:
    """Les textes écrits entre guillemets dans un script. Un nom fabriqué en route (`f"{n}.wav"`) n'y est
    pas, un script qui ne se lit pas non plus : il ne tournerait pas."""
    try:
        with python_warnings.catch_warnings():
            python_warnings.simplefilter("ignore")  # un « \\d » mal échappé n'est pas notre affaire
            tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return set()
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def _files_named_in(codes: list[str], warnings: list[str]) -> list[str]:
    """Les fichiers que les scripts nomment : ceux dont le nom existe dans un magasin déclaré. Un nom qui
    n'y est pas n'est peut-être pas un fichier, on n'en dit rien."""
    directories = list(extensions.file_stores().values())
    found = []
    for name in sorted(set().union(*map(quoted_in, codes))):
        path = Path(name)
        # `os.path.isfile` et non `Path.is_file` : un texte trop long pour être un nom rend False.
        if path.is_absolute():
            if os.path.isfile(path):
                warnings.append(f"Un script désigne « {name} » par son chemin complet : non exporté")
        elif ".." not in path.parts and any(os.path.isfile(d / path) for d in directories):
            found.append(name)
    if found:
        warnings.append(
            f"Nommé dans un script : {', '.join(f'« {n} »' for n in found)}. Exporté, mais si l'import doit "
            "le renommer, le script gardera l'ancien nom : l'import dira lequel corriger"
        )
    return found


def _archive_file_paths(archive) -> list[tuple[str, Path]]:
    """(nom, dossier source) pour chaque fichier listé dans l'archive. Un seul magasin déclaré
    en pratique (les sons) ; on prend le premier qui contient réellement le fichier."""
    stores = list(extensions.file_stores().values())
    pairs = []
    for name in archive.audio:
        for directory in stores:
            if (directory / name).is_file():
                pairs.append((name, directory))
                break
    return pairs


def _referenced_files(blocks: list[tuple[str, dict]], warnings: list[str]) -> list[str]:
    """Fichiers que ces blocs référencent, à emporter dans l'archive.

    Le noyau ne sait pas qu'il s'agit de sons : un pack déclare « les champs de ce type portent
    un chemin relatif à ce dossier » (`extensions.register_file_store`), et on lit les champs
    de référence du bloc comme n'importe quels autres. Signale ce qui ne peut pas voyager
    (chemin absolu, sortie du dossier, fichier manquant)."""
    stores = extensions.file_stores()
    files: dict[str, None] = {}
    for block_type, config in blocks:
        for table, _key, _multi, values in references(block_type, config):
            directory = stores.get(table)
            if directory is None:
                continue
            for name in map(str, values):
                path = Path(name)
                if path.is_absolute() or ".." in path.parts:
                    warnings.append(f"Fichier « {name} » hors de la bibliothèque : non exporté")
                elif not (directory / path).is_file():
                    warnings.append(f"Fichier « {name} » introuvable : non exporté")
                else:
                    files[name] = None
    return list(files)


def build_archive(session: Session, project_id: int) -> tuple[ProjectArchive, list[str]]:
    project = get_project(session, project_id)
    where = lambda model: select(model).where(model.project_id == project_id)  # noqa: E731
    warnings: list[str] = []

    views = []
    blocks: list[tuple[str, dict]] = []
    codes: list[str] = []
    for view in session.exec(where(View).where(View.is_template == False)).all():  # noqa: E712
        widgets = []
        codes.append(view.init_script or "")
        for widget in view.widgets:
            flow = widget.block_flow.graph_data if widget.block_flow else None
            for node in (flow or {}).get("nodes", []):
                blocks.append((node.get("type", ""), node.get("data", {})))
            codes += scripts_in(flow)
            widgets.append(
                ArchiveWidget(
                    id=widget.id,
                    local_no=widget.local_no,
                    kind=widget.kind,
                    layout=widget.layout,
                    style=widget.style,
                    bindings=[ArchiveBinding(kind=b.kind, config=b.config) for b in widget.bindings],
                    flow=flow,
                )
            )
        views.append(
            ArchiveView(
                id=view.id,
                name=view.name,
                description=view.description,
                canvas_mode=view.canvas_mode.value,
                canvas_config=view.canvas_config,
                init_script=view.init_script,
                widgets=widgets,
            )
        )

    entities = list(session.exec(where(Entity)).all())
    # Une entité peut contenir des configurations de blocs (une séquence en contient une par
    # bloc de sa timeline) : elles comptent comme des blocs du projet, car elles peuvent
    # référencer un fichier à emporter ou un bloc perso à proposer à l'import. Reconnues à
    # leur forme — `{type, config}` — plutôt qu'au `kind` de l'entité, que le noyau ignore.
    for entity in entities:
        blocks += _nested_block_configs(entity.data)
        codes += scripts_in(entity.data)

    files = _referenced_files(blocks, warnings)
    files += [name for name in _files_named_in(codes, warnings) if name not in files]
    archive = ProjectArchive(
        exported_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        project=ArchiveProject(name=project.name),
        devices=[
            ArchiveDevice(id=d.id, name=d.name, kind=d.kind, config=d.config)
            for d in session.exec(where(Device)).all()
        ],
        entities=[ArchiveEntity(id=e.id, kind=e.kind, name=e.name, data=e.data) for e in entities],
        views=views,
        audio=files,
        blocks=_custom_blocks({t for t, _ in blocks}, warnings),
    )
    return archive, warnings


def export_project(session: Session, project_id: int) -> tuple[str, list[str]]:
    """Écrit l'archive dans un fichier temporaire (les sons peuvent être gros : pas de zip en
    mémoire) et renvoie (chemin, avertissements). L'appelant supprime le fichier."""
    archive, warnings = build_archive(session, project_id)
    handle = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    with zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("project.json", archive.model_dump_json(indent=1))
        for name, directory in _archive_file_paths(archive):
            zf.write(directory / name, f"audio/{name}")
    handle.close()
    return handle.name, warnings
