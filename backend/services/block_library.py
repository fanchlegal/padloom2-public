"""Blocs bibliothèque : CRUD sur les fichiers de `blocks/library/` — pas de
modèle en base (cf. .dev/DECISIONS.md DEC-15). Ce service ne fait que valider
les entrées et déléguer à `blocks.library`, qui porte la donnée réelle.
"""

import re

import pack_loader
from blocks import library
from blocks.registry import BLOCK_HANDLERS
from errors import BlockLibraryError, NotFoundError
from schemas.block_library import BlockLibraryCreate, BlockLibraryMove, BlockLibraryUpdate

_KIND_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")


def _validate_kind(kind: str) -> None:
    if not _KIND_RE.match(kind):
        raise BlockLibraryError(
            "Le nom du bloc (kind) doit être en minuscules/chiffres/underscores, "
            "3 à 64 caractères, commençant par une lettre"
        )
    if kind in BLOCK_HANDLERS:
        raise BlockLibraryError(f"'{kind}' est déjà un bloc natif — choisis un autre nom")


def list_library() -> dict:
    return {"blocks": library.catalog(), "errors": library.errors()}


def get_library_block(kind: str) -> dict:
    path = library.path_for(kind)
    if not path.exists():
        raise NotFoundError("BlockLibrary", kind)
    return {
        "meta": library.get_meta(kind),
        "source": library.read_source(kind),
        "error": library.errors().get(path.name),
    }


def create_library_block(data: BlockLibraryCreate) -> dict:
    _validate_kind(data.kind)
    if library.path_for(data.kind).exists():
        raise BlockLibraryError(f"Un bloc '{data.kind}' existe déjà")
    if data.pack and not (pack_loader.PACKS_DIR / data.pack).is_dir():
        raise BlockLibraryError(f"Pack inconnu : '{data.pack}'")
    meta = library.write_source(data.kind, data.source, data.pack)
    return {"meta": meta, "source": data.source, "error": None}


def update_library_block(kind: str, data: BlockLibraryUpdate) -> dict:
    if not library.path_for(kind).exists():
        raise NotFoundError("BlockLibrary", kind)
    meta = library.write_source(kind, data.source)
    return {"meta": meta, "source": data.source, "error": None}


def personalize_library_block(kind: str) -> dict:
    if library.get_meta(kind) is None:
        raise NotFoundError("BlockLibrary", kind)
    meta = library.personalize(kind)
    return {"meta": meta, "source": library.read_source(meta["kind"]), "error": None}


def move_library_block(kind: str, data: BlockLibraryMove) -> dict:
    if not library.path_for(kind).exists():
        raise NotFoundError("BlockLibrary", kind)
    if not (pack_loader.PACKS_DIR / data.pack).is_dir():
        raise BlockLibraryError(f"Pack inconnu : '{data.pack}'")
    meta = library.move_source(kind, data.pack)
    return {"meta": meta, "source": library.read_source(kind), "error": None}


def delete_library_block(kind: str) -> None:
    if not library.path_for(kind).exists():
        raise NotFoundError("BlockLibrary", kind)
    library.delete_source(kind)


def reload_library() -> dict:
    library.reload()
    return list_library()
