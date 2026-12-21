"""Registre des « entités » référençables depuis un champ `ref` (cf.
CAHIER_DES_CHARGES.md §2 invariant 4, tâche R1).

Un `kind` est une chaîne libre — `device`, `fixture`, `scene`, `view`… — associée
à une fonction qui sait en lister les enregistrements sous la forme
`[{"id": ..., "name": ...}]`. C'est tout ce que le frontend a besoin de savoir
pour remplir un menu déroulant, quel que soit le domaine.

**Ce module ne connaît aucun domaine** (invariant 1) : il ne contient que le
registre. Les listeurs eux-mêmes sont enregistrés depuis `entity_sources.py`, qui
sera découpé en packs par la tâche R4.

Les champs autres que `id` et `name` renvoyés par un listeur sont transmis tels
quels et servent au filtrage côté client (`field.filter`) — par exemple le `kind`
d'un Device, pour qu'un bloc DMX ne propose pas un port MIDI.
"""

from typing import Callable

from sqlmodel import Session

import pack_loader
from errors import NotFoundError

Lister = Callable[[Session, int | None], list[dict]]
# Vérifie/normalise le `data` d'une entité avant écriture, et lève une exception métier si
# la forme est incohérente. Le noyau ne sait pas ce qu'est un rôle de projecteur ; le pack
# qui déclare le `kind`, si.
Validator = Callable[[Session, dict], dict]

_REGISTRY: dict[str, Lister] = {}
_VALIDATORS: dict[str, Validator] = {}
_META: dict[str, dict] = {}


def register(
    kind: str,
    lister: Lister,
    validator: Validator | None = None,
    label: str | None = None,
    fields: list[dict] | None = None,
    editable: bool = False,
    page: str | None = None,
    scoped: bool = True,
) -> None:
    """`fields` : la description des champs de `data`, dans le même vocabulaire que les champs
    de bloc (cf. schemas/block_library.py). C'est ce qui permet au frontend de donner une page
    d'édition à un `kind` qu'il n'a jamais vu — `editable=True` le fait apparaître dans la
    navigation. Un kind « virtuel » (les groupes audio) reste listable sans être éditable.

    `scoped=False` : bibliothèque globale, partagée par tous les projets (le noyau ne peut
    pas le deviner, c'est le pack qui le dit).

    Le pack d'origine est estampillé tout seul : c'est le chargeur qui sait quel `setup()` il
    exécute. Il sert à masquer un pack dans l'interface d'un projet donné — un kind sans pack
    (ceux du noyau) n'est jamais masquable."""
    _REGISTRY[kind] = lister
    if validator is not None:
        _VALIDATORS[kind] = validator
    _META[kind] = {
        "kind": kind,
        "label": label or kind,
        "fields": fields or [],
        "editable": editable,
        "page": page or (f"/entities/{kind}" if editable else None),
        "scoped": scoped,
        "pack": pack_loader.current_pack(),
    }


def meta() -> list[dict]:
    return [_META[kind] for kind in kinds()]


def validate(session: Session, kind: str, data: dict) -> dict:
    """`data` normalisé par le validateur du pack, ou tel quel s'il n'y en a pas."""
    validator = _VALIDATORS.get(kind)
    return validator(session, data) if validator else data


def kinds() -> list[str]:
    return sorted(_REGISTRY)


def list_entities(session: Session, kind: str, project_id: int | None) -> list[dict]:
    lister = _REGISTRY.get(kind)
    if lister is None:
        raise NotFoundError("Type d'entité", kind)
    return lister(session, project_id)
