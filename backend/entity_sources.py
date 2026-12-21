"""Les types d'entités que le noyau déclare lui-même : Device, Vue, Widget et Macro.

Ce ne sont pas des lignes d'`Entity` — ce sont des tables du noyau — mais ils se listent par
le même registre, pour qu'un champ `ref` les vise comme n'importe quoi d'autre. Tout le reste
(projecteur, mémoire, séquence, groupe audio) est déclaré par un pack, dans son `setup()`.
"""

from sqlmodel import Session, select

import entities
from models import Device, Entity, View

# Le `kind` sous lequel se range la liste des packs masqués d'un projet.
PACK_VISIBILITY = "pack_visibility"
# Celui d'une macro : un script de construction gardé sous un nom (cf. `_macros`).
MACRO = "macro"


def _devices(session: Session, project_id: int | None) -> list[dict]:
    # `kind` est renvoyé en plus : un bloc DMX filtre sur lui pour ne pas proposer un port MIDI.
    query = select(Device)
    if project_id is not None:
        query = query.where(Device.project_id == project_id)
    return [{"id": d.id, "name": d.name, "kind": d.kind} for d in session.exec(query).all()]


def _views(session: Session, project_id: int | None) -> list[dict]:
    # Les modèles (is_template) ont project_id=NULL et ne sont pas des cibles de `switch_view`.
    query = select(View)
    if project_id is not None:
        query = query.where(View.project_id == project_id)
    return [{"id": v.id, "name": v.name} for v in session.exec(query).all() if not v.is_template]


def _widgets(session: Session, project_id: int | None) -> list[dict]:
    """Widgets du projet, toutes vues confondues — un widget qui en surveille un autre
    (ex. le Lecteur audio) n'est pas limité à sa propre vue : les groupes de lecture audio
    sont globaux au process, pas scopés par vue."""
    query = select(View)
    if project_id is not None:
        query = query.where(View.project_id == project_id)
    out = []
    for view in session.exec(query).all():
        for widget in view.widgets:
            label = widget.style.get("label") or widget.kind
            out.append({"id": widget.id, "name": f"{view.name} — {label} (#{widget.local_no})"})
    return out



def _pack_visibility(session: Session, project_id: int | None) -> list[dict]:
    """Les packs masqués dans l'interface d'un projet — une ligne `Entity` par projet, au plus.

    Stocké dans la table générique plutôt que dans une colonne de `Project` : c'est exactement
    la forme qu'`Entity` sert (un enregistrement rattaché à un projet, avec un blob JSON), donc
    ni migration ni champ de plus sur un modèle du noyau. `editable=False` : la case à cocher
    vit sur la page Projets, pas dans une page d'entité générique.

    **Masquer n'éteint rien** : le pack reste chargé, ses blocs continuent de tourner, ses
    widgets de s'afficher dans les vues existantes. Seules les palettes et la navigation
    filtrent. Un projet reste donc ouvrable partout, et aucun flow ne peut casser.
    """
    query = select(Entity).where(Entity.kind == PACK_VISIBILITY)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return [
        {"id": e.id, "name": e.name, "hidden": list(e.data.get("hidden") or [])}
        for e in session.exec(query).all()
    ]


def _macros(session: Session, project_id: int | None) -> list[dict]:
    """Les macros du projet : un script Python qu'on garde et qu'on relance depuis /macros.

    Une macro construit des vues et des widgets avec les verbes de `pl` (`pl.create_view`,
    `pl.set_flow`…) au lieu qu'on les repose à la main. Le noyau la déclare lui-même, et pas
    un pack, parce que ce qu'elle manipule — vues, widgets, flows, liaisons — est le noyau ;
    aucun domaine n'entre en jeu.

    Rangée dans la table générique `Entity` plutôt que dans un modèle à elle, pour la même
    raison que `_pack_visibility` : c'est exactement ce qu'`Entity` sert (un enregistrement
    nommé, rattaché à un projet, avec un blob JSON), donc ni migration ni table de plus.

    Listée mais pas `editable` : la page générique d'entités saurait éditer un champ `python`,
    mais n'aurait pas où afficher ce qu'une exécution a fait ou raté. La page dédiée `/macros`
    s'en charge, et c'est la barre de navigation qui la range sous « Construire » — une macro
    construit des vues, elle ne déclare rien.
    """
    query = select(Entity).where(Entity.kind == MACRO)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return [{"id": e.id, "name": e.name} for e in session.exec(query).all()]


def register_all() -> None:
    entities.register("device", _devices, label="Périphérique")
    entities.register("view", _views, label="Vue")
    entities.register("widget", _widgets, label="Widget")
    entities.register(PACK_VISIBILITY, _pack_visibility, label="Packs masqués")
    entities.register(MACRO, _macros, label="Macros")
