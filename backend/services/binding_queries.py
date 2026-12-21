"""Lecture des déclencheurs externes d'un widget, pour les packs qui écoutent une entrée.

Générique : ces fonctions ne savent pas ce qu'est un binding « midi », seulement qu'un widget
peut en porter de plusieurs sortes. Déplacé depuis `backend/domain_entities.py` en R4.
"""

from typing import TYPE_CHECKING, Iterable

from sqlmodel import Session, select

if TYPE_CHECKING:
    from models import Widget


# --- déclencheurs externes (pack midi, pack osc) -----------------------------------


def of_kind(
    session: Session, kind: str, view_ids: Iterable[int] | None = None
) -> list[tuple["Widget", dict]]:
    """`[(widget, config)]` pour tous les bindings d'une sorte, en UNE requête.

    Passer par une jointure plutôt que par `widget.bindings` : `midi_dispatch` résout un
    binding à chaque message MIDI entrant, et un accès paresseux par widget ferait autant de
    requêtes que de widgets sur le chemin critique (même classe de problème que BUG-008).
    """
    from models import Binding, Widget

    query = select(Widget, Binding).where(Binding.widget_id == Widget.id, Binding.kind == kind)
    if view_ids is not None:
        query = query.where(Widget.view_id.in_(list(view_ids)))
    return [(widget, binding.config) for widget, binding in session.exec(query).all()]


def first_of_kind(session: Session, widget_id: int, kind: str) -> dict | None:
    """La config du premier binding de cette sorte sur ce widget, ou None. Un widget peut en
    porter plusieurs (c'est tout l'intérêt de la table `binding`) ; les usages qui n'en
    attendent qu'un — le retour LED d'un pad — prennent le premier."""
    from models import Binding

    row_found = session.exec(
        select(Binding).where(Binding.widget_id == widget_id, Binding.kind == kind)
    ).first()
    return None if row_found is None else row_found.config
