"""Chargement dynamique des blocs : un fichier = un bloc, un dict `BLOCK`
(métadonnées, cf. `schemas/block_library.py`) et une fonction
`async def run(ctx: dict, config: dict, pl: Pl) -> str | None` qui retourne le handle
de sortie à déclencher (cf. .dev/DECISIONS.md DEC-15).

Les blocs vivent dans `packs/<nom>/blocks/` depuis R4 : le noyau n'en fournit aucun, il
globe les dossiers que `packs.py` lui indique. Un bloc créé depuis l'éditeur intégré va
dans `packs/base/blocks/` — c'est le pack « sans domaine », celui qu'aucune installation
ne retire. Sauf en paquet installé (`uv tool install`, DEC-128) : `packs/` y est remplacé à
chaque mise à jour, l'éditeur écrit donc dans le dossier de données. Les blocs des packs y sont en
lecture seule : `personalize` en fait une copie sous un autre nom, que l'éditeur modifie, pendant que
l'original continue de suivre les mises à jour (DEC-140). Une copie au même nom faite avant cela
remplace encore l'original.

Le nom du fichier doit correspondre à `BLOCK['kind']` — c'est ce qui permet aux
endpoints CRUD (`routers/block_library.py`) de retrouver un bloc par son identifiant sans
base de données séparée : le fichier EST la donnée.
"""

import importlib
import importlib.util
import re
import sys
from pathlib import Path
from typing import Awaitable, Callable

from sqlmodel import Session

import db
import pack_loader
from errors import BlockLibraryError

from .pl import Pl
from .registry import FireFn, Handler
from .types import BlockResult

# Une copie du dépôt a son `pyproject.toml` à côté de `packs/` ; le paquet installé, non.
INSTALLED = not (pack_loader.PACKS_DIR.parent / "pyproject.toml").exists()

# Où atterrit un bloc créé depuis l'éditeur intégré : le pack sans domaine, ou le dossier de
# données en paquet installé (sinon il serait perdu à la mise à jour suivante).
DEFAULT_PACK_DIR = db.DATA_DIR / "blocks" if INSTALLED else pack_loader.PACKS_DIR / "base" / "blocks"

RunFn = Callable[[dict, dict, Pl], Awaitable[str | None]]

_catalog: dict[str, dict] = {}
_runners: dict[str, RunFn] = {}
_errors: dict[str, str] = {}


def _dirs() -> list[Path]:
    """Les dossiers de blocs. Le dossier de l'éditeur, s'il n'est pas celui d'un pack, passe en
    premier : sa copie d'un bloc remplace l'original."""
    dirs = pack_loader.block_dirs()
    return dirs if DEFAULT_PACK_DIR in dirs else [DEFAULT_PACK_DIR, *dirs]


def path_for(kind: str) -> Path:
    """Le fichier d'un bloc existant, où qu'il soit ; sinon l'emplacement où il serait créé."""
    for directory in _dirs():
        candidate = directory / f"{kind}.py"
        if candidate.exists():
            return candidate
    return DEFAULT_PACK_DIR / f"{kind}.py"


def _module_name(path: Path) -> str | None:
    """`packs/dmx/blocks/dmx_output.py` -> `packs.dmx.blocks.dmx_output`, pour qu'un bloc puisse
    écrire `from .. import entities` comme n'importe quel module de son pack. Un dossier de blocs
    hors de `packs/` (les tests, qui isolent le catalogue sur un dossier temporaire) n'a pas de
    nom de module : il est chargé par chemin, sans imports relatifs possibles."""
    try:
        parts = path.resolve().relative_to(pack_loader.PACKS_DIR.parent).with_suffix("").parts
    except ValueError:
        # Copie d'un bloc de pack dans le dossier de l'éditeur : même nom de module que
        # l'original, pour que ses imports relatifs (`from .. import entities`) marchent encore.
        for directory in pack_loader.block_dirs():
            if directory != path.parent and (directory / path.name).exists():
                return f"packs.{directory.parent.name}.blocks.{path.stem}"
        return None
    return ".".join(parts) if parts[0] == "packs" else None


def _load_module(path: Path) -> tuple[dict, RunFn]:
    name = _module_name(path)
    try:
        if name is not None and path.resolve().is_relative_to(pack_loader.PACKS_DIR.parent):
            module = sys.modules.get(name)
            if module is not None and Path(module.__file__ or "").resolve() != path.resolve():
                del sys.modules[name]  # c'était la copie de l'éditeur, retirée depuis
                module = None
            module = importlib.reload(module) if module is not None else importlib.import_module(name)
        else:
            spec = importlib.util.spec_from_file_location(name or f"padloom2_block_{path.stem}", path)
            if spec is None or spec.loader is None:
                raise BlockLibraryError(f"{path.name} : fichier illisible")
            module = importlib.util.module_from_spec(spec)
            if name is not None:
                sys.modules[name] = module
            spec.loader.exec_module(module)
    except BlockLibraryError:
        raise
    except Exception as exc:
        raise BlockLibraryError(f"{path.name} : erreur au chargement — {exc}") from exc

    meta = getattr(module, "BLOCK", None)
    run_fn = getattr(module, "run", None)
    if not isinstance(meta, dict) or "kind" not in meta:
        raise BlockLibraryError(f"{path.name} : doit définir un dict BLOCK avec au moins la clé 'kind'")
    if not callable(run_fn):
        raise BlockLibraryError(f"{path.name} : doit définir une fonction 'run(ctx, config, pl)'")
    return meta, run_fn


def reload() -> list[str]:
    """Recharge tout le catalogue depuis le disque. Un fichier invalide est
    ignoré plutôt que de bloquer les autres — au démarrage de l'app comme sur
    le bouton "recharger" de l'éditeur in-app, un seul bloc cassé ne doit pas
    priver l'opérateur de tous les autres pendant un spectacle. Renvoie les
    messages d'erreur rencontrés (liste vide si tout est valide)."""
    DEFAULT_PACK_DIR.mkdir(parents=True, exist_ok=True)
    catalog: dict[str, dict] = {}
    runners: dict[str, RunFn] = {}
    errors: dict[str, str] = {}
    overridden: set[str] = set()  # fichiers copiés dans le dossier de l'éditeur
    for directory in _dirs():
        is_editor_dir = directory == DEFAULT_PACK_DIR and DEFAULT_PACK_DIR not in pack_loader.block_dirs()
        for path in sorted(directory.glob("*.py")):
            if path.name.startswith("_") or path.name in overridden:
                continue
            try:
                meta, run_fn = _load_module(path)
            except BlockLibraryError as exc:
                errors[path.name] = str(exc)
                continue
            if is_editor_dir:
                overridden.add(path.name)
                name = _module_name(path)
                # Une copie personnalisée dit de quel pack elle vient (`BLOCK["pack"]`).
                pack_name = name.split(".")[1] if name else meta.get("pack", "base")
            else:
                pack_name = directory.parent.name
            kind = meta["kind"]
            if kind in catalog:
                errors[path.name] = f"kind '{kind}' déjà utilisé par {catalog[kind]['source_file']}"
                continue
            # `pack` sert au rangement de la palette : un bloc sait d'où il vient.
            # `readonly` : bloc d'un pack dans le paquet installé — on le personnalise, on ne le modifie pas.
            catalog[kind] = {
                **meta,
                "source_file": path.name,
                "pack": pack_name,
                "readonly": INSTALLED and not is_editor_dir,
            }
            runners[kind] = run_fn

    _catalog.clear()
    _catalog.update(catalog)
    _runners.clear()
    _runners.update(runners)
    _errors.clear()
    _errors.update(errors)
    return list(errors.values())


def catalog() -> list[dict]:
    return list(_catalog.values())


def errors() -> dict[str, str]:
    return dict(_errors)


def get_meta(kind: str) -> dict | None:
    return _catalog.get(kind)


def read_source(kind: str) -> str:
    return path_for(kind).read_text()


def write_source(kind: str, source: str, pack: str | None = None) -> dict:
    """Écrit le fichier puis recharge pour valider — si le nouveau code est
    invalide, l'écriture est annulée (fichier précédent restauré, ou supprimé
    s'il s'agit d'une création) plutôt que de laisser un fichier cassé sur
    disque qui ferait échouer les autres blocs au prochain redémarrage."""
    path = path_for(kind)
    _refuse_readonly(kind)
    if INSTALLED:  # jamais dans le paquet : le dossier de données
        path = DEFAULT_PACK_DIR / f"{kind}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
    elif pack and not path.exists():  # `pack` ne sert qu'à la création
        path = pack_loader.PACKS_DIR / pack / "blocks" / f"{kind}.py"
        path.parent.mkdir(exist_ok=True)
    previous = path.read_text() if path.exists() else None
    path.write_text(source)
    reload()
    meta = _catalog.get(kind)
    if meta is None:
        message = _errors.get(path.name) or (
            f"Le fichier doit déclarer BLOCK['kind'] == '{kind}' (dérivé du nom de fichier)"
        )
        if previous is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(previous)
        reload()
        raise BlockLibraryError(message)
    return meta


def _refuse_readonly(kind: str) -> None:
    meta = _catalog.get(kind)
    if meta is not None and meta.get("readonly"):
        raise BlockLibraryError(f"Le bloc « {kind} » est fourni par un pack : personnalise-le pour le modifier")


def personalize(kind: str) -> dict:
    """Copie modifiable d'un bloc, sous le nom libre suivant (`<kind>_perso`, `<kind>_perso2`…). Le
    code est recopié avec son nouveau `kind`, « (perso) » au libellé, le pack d'origine dans `BLOCK`
    et ses imports relatifs rendus absolus : la copie peut vivre hors du dossier de son pack."""
    meta = _catalog.get(kind)
    if meta is None:
        raise BlockLibraryError(f"Bloc inconnu : '{kind}'")
    pack = meta["pack"]
    new_kind, n = f"{kind}_perso", 2
    while path_for(new_kind).exists() or new_kind in _catalog:
        new_kind, n = f"{kind}_perso{n}", n + 1
    source = read_source(kind)
    source = re.sub(
        r"""(["']kind["']\s*:\s*)["'][^"']*["']""", rf'\1"{new_kind}", "pack": "{pack}"', source, count=1
    )
    source = re.sub(r"""(["']label["']\s*:\s*)(["'])(.*?)\2""", r"\1\2\3 (perso)\2", source, count=1)
    # ponytail: seuls `from ..x` et `from .. import` sont réécrits, les seuls qu'emploient les packs.
    source = re.sub(r"\bfrom \.\.(?=\w)", f"from packs.{pack}.", source)
    source = re.sub(r"\bfrom \.\. ", f"from packs.{pack} ", source)
    return write_source(new_kind, source, pack)


def move_source(kind: str, pack: str) -> dict:
    """Déplace le fichier d'un bloc vers `packs/<pack>/blocks/`. Si le bloc ne se recharge pas
    depuis son nouvel emplacement (import relatif propre à l'ancien pack), on remet le fichier."""
    if INSTALLED:
        raise BlockLibraryError("padloom2 installé : les blocs de l'éditeur restent dans le dossier de données")
    _refuse_readonly(kind)
    path = path_for(kind)
    dest = pack_loader.PACKS_DIR / pack / "blocks" / path.name
    if dest == path:
        return _catalog[kind]
    if dest.exists():
        raise BlockLibraryError(f"Le pack '{pack}' a déjà un fichier {path.name}")
    dest.parent.mkdir(exist_ok=True)
    path.rename(dest)
    reload()
    meta = _catalog.get(kind)
    if meta is None:
        message = _errors.get(dest.name) or "Le bloc ne se recharge pas depuis ce pack"
        dest.rename(path)
        reload()
        raise BlockLibraryError(message)
    return meta


def delete_source(kind: str) -> None:
    path = path_for(kind)
    if INSTALLED and path.parent != DEFAULT_PACK_DIR:
        raise BlockLibraryError(f"Le bloc « {kind} » est fourni par un pack : il ne se supprime pas")
    if path.exists():
        path.unlink()
    reload()


def get_handler(kind: str) -> Handler | None:
    """Adapte un bloc bibliothèque à la signature `Handler` du moteur existant
    (`blocks/engine.py`) — même contrat que les blocs codés en dur."""
    run_fn = _runners.get(kind)
    if run_fn is None:
        return None

    async def handler(data: dict, ctx: dict, session: Session, fire: FireFn) -> BlockResult:
        handle = await run_fn(
            ctx,
            data,
            Pl(session, fire=fire, view_id=ctx.get("view_id"), widget_id=ctx.get("widget_id")),
        )
        return BlockResult(handle=handle or "default")

    return handler
