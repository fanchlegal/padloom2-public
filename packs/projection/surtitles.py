"""Les surtitres : les listes d'un projet, la place dans chacune, ce qui est à l'écran.

Une liste est une `Entity` : elle voyage avec le projet. La place, elle, vit ici, une par liste :
`n` est le dernier surtitre montré (0 : aucun encore), et l'effacer ne la change pas.

Le texte est relu dans la base à chaque geste, et à chaque message envoyé aux écrans (toutes les deux
secondes) : une correction arrive seule devant le public. Si des paragraphes ont été ajoutés ou
retirés, la place suit le surtitre, pas son numéro.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from itertools import groupby

from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from errors import InvalidEntityError
from models import Entity, View

from . import screen

KIND = "surtitres"
MAX_TEXT = 1_000_000
BLANK = {"-", "–", "—"}
SIZE, HEIGHT = (7, 2, 30), (100, 0, 100)  # défaut, minimum, maximum

FIELDS = [
    {
        "key": "texte",
        "label": "Surtitres",
        "type": "text",
        "multiline": True,
        "hint": "Un par paragraphe, séparés par une ligne vide. Un tiret seul : un surtitre vide.",
    },
    {
        "key": "taille",
        "label": "Taille (% de la hauteur de l'écran)",
        "type": "number",
        "default": SIZE[0],
        "min": SIZE[1],
        "max": SIZE[2],
    },
    {
        "key": "hauteur",
        "label": "Position (0 : en haut, 100 : en bas)",
        "type": "number",
        "default": HEIGHT[0],
        "min": HEIGHT[1],
        "max": HEIGHT[2],
    },
]


class SurtitleError(Exception):
    """Un geste impossible : l'écran reste tel quel, le message part dans le flow."""


@dataclass
class _List:
    name: str = ""
    lines: list[str] = field(default_factory=list)
    size: float = SIZE[0]
    height: float = HEIGHT[0]
    n: int = 0


_lists: dict[int, _List] = {}
_current: int | None = None  # la dernière liste lancée
_visible = False
# Faux : rien n'a été demandé depuis le démarrage du serveur. L'écran garde alors son surtitre, et
# rend sa place au serveur (`recall`).
_asked = False


def split(text: str) -> list[str]:
    """Un surtitre par paragraphe. Les lignes vides en trop ne comptent pas (un texte collé en est
    plein) : un surtitre vide voulu s'écrit avec un tiret seul."""
    lines = [line.strip() for line in text.splitlines()]
    paragraphs = ["\n".join(group) for filled, group in groupby(lines, bool) if filled]
    return ["" if p in BLANK else p for p in paragraphs]


def _number(value: object, bounds: tuple[float, float, float]) -> float:
    default, low, high = bounds
    try:
        return max(low, min(high, float(value)))  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return default


def validate(_session: Session | None, data: dict) -> dict:
    text = data.get("texte") or ""
    if not isinstance(text, str):
        raise InvalidEntityError("Surtitres : `texte` doit être du texte")
    if len(text) > MAX_TEXT:
        raise InvalidEntityError(f"Surtitres : {MAX_TEXT} caractères au plus")
    return {
        "texte": text,
        "taille": _number(data.get("taille"), SIZE),
        "hauteur": _number(data.get("hauteur"), HEIGHT),
    }


def _follow(old: list[str], new: list[str], n: int) -> tuple[int, bool]:
    """Où est passé le surtitre `n` : `(nouvelle place, encore là)`. Retiré, la place devient celle
    d'avant, pour que le suivant soit bien celui qui venait après lui."""
    at = n - 1
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if not i1 <= at < i2:
            continue
        if tag == "delete":
            return j1, False
        if i2 - i1 == j2 - j1:
            return j1 + at - i1 + 1, True
        # Corrigé en même temps qu'un voisin était ajouté ou retiré : le plus ressemblant.
        return max(range(j1, j2), key=lambda j: SequenceMatcher(None, old[at], new[j]).ratio()) + 1, True
    return 0, False


def _load(session: Session, list_id: int) -> _List | None:
    """La liste telle qu'elle est dans la base, place comprise ; None si elle n'existe plus."""
    global _current, _visible
    # Des colonnes, pas l'objet : une session déjà ouverte rendrait celui qu'elle a gardé.
    row = session.exec(select(Entity.name, Entity.data).where(Entity.id == list_id, Entity.kind == KIND)).first()
    if row is None:
        _lists.pop(list_id, None)
        if _current == list_id:
            _current, _visible = None, False
        return None
    name, stored = row
    try:
        data = validate(None, stored or {})
    except InvalidEntityError:  # importée d'une archive faite à la main
        data = validate(None, {})
    known = _lists.setdefault(list_id, _List(name))
    lines = split(data["texte"])
    if known.n and lines != known.lines:
        if name != known.name and not set(lines) & set(known.lines):
            # Une autre liste, qui a repris le numéro d'une liste supprimée.
            known.n, there = 0, False
        else:
            known.n, there = _follow(known.lines, lines, known.n)
        if _current == list_id and not there:
            _visible = False
    known.name, known.lines = name, lines
    known.size, known.height = data["taille"], data["hauteur"]
    return known


def _open(session: Session, list_id: object) -> tuple[int, _List]:
    if not list_id:
        raise SurtitleError("Aucune liste de surtitres choisie")
    found = _load(session, list_id) if isinstance(list_id, int) else None
    if found is None:
        raise SurtitleError(f"Liste de surtitres {list_id} introuvable")
    if not found.lines:
        raise SurtitleError(f"La liste « {found.name} » est vide")
    return list_id, found


def _show(list_id: int | None, visible: bool) -> None:
    global _current, _visible, _asked
    _current, _visible, _asked = list_id, visible, True
    screen.wake()


def forward(session: Session, list_id: object) -> None:
    """Le suivant ; après le dernier, plus rien à l'écran."""
    key, found = _open(session, list_id)
    more = found.n < len(found.lines)
    found.n += more
    _show(key, more)


def back(session: Session, list_id: object) -> None:
    """Ce qui était montré juste avant : le précédent, ou celui qu'on vient d'effacer."""
    key, found = _open(session, list_id)
    if _visible and _current == key:
        found.n -= 1
    _show(key, found.n > 0)


def go_to(session: Session, list_id: object, number: object) -> None:
    """Le surtitre n° `number` ; 0 : avant le premier, rien à l'écran."""
    key, found = _open(session, list_id)
    try:
        n = int(number)  # type: ignore[call-overload]
    except (TypeError, ValueError, OverflowError):
        raise SurtitleError("Aucun numéro de surtitre donné")
    if not 0 <= n <= len(found.lines):
        raise SurtitleError(f"Pas de surtitre n° {n} : « {found.name} » en a {len(found.lines)}")
    found.n = n
    _show(key, n > 0)


def clear() -> None:
    _show(_current, False)


def press(ctx: dict, gesture: Callable[..., None], *args: object) -> str:
    """Ce que font les blocs : le geste, ou la sortie `error` sans toucher à l'écran."""
    try:
        gesture(*args)
    except SurtitleError as exc:
        ctx["projection_error"] = str(exc)
        return "error"
    return "success"


def on_screen(session: Session) -> dict | None:
    """Le surtitre tel que l'écran le reçoit ; None : rien de demandé, il garde le sien."""
    if _current is not None:
        try:
            _load(session, _current)
        except SQLAlchemyError:
            pass  # base occupée : le texte déjà connu vaut mieux qu'un écran sans nouvelles
        finally:
            session.close()  # rend la connexion : celle de l'écran reste ouverte tout le spectacle
    if not _asked:
        return None
    if _current is None:
        return {"liste": None, "n": 0, "texte": None, "taille": SIZE[0], "hauteur": HEIGHT[0]}
    now = _lists[_current]
    return {
        "liste": _current,
        "n": now.n,
        "texte": now.lines[now.n - 1] if _visible else None,
        "taille": now.size,
        "hauteur": now.height,
    }


def recall(session: Session, seen: object) -> None:
    """Le serveur vient de redémarrer et un écran resté ouvert dit où il en est : on reprend là,
    plutôt qu'au premier surtitre."""
    if _asked or not isinstance(seen, dict):
        return
    list_id, n = seen.get("liste"), seen.get("n")
    if not isinstance(list_id, int) or not isinstance(n, int):
        return
    try:
        found = _load(session, list_id)
    finally:
        session.close()
    if found is None:
        _show(None, False)
        return
    found.n = max(0, min(n, len(found.lines)))
    _show(list_id, seen.get("visible") is True and found.n > 0)


def booth(session: Session, view_id: int | None) -> dict:
    """Ce que la régie doit voir : le surtitre en cours et le suivant. Tant que rien n'est lancé,
    la liste du projet de la vue, s'il n'en a qu'une."""
    try:
        shown = _load(session, _current) if _current is not None else None
        if shown is None and view_id is not None:
            view = session.get(View, view_id)
            ids = session.exec(
                select(Entity.id).where(Entity.kind == KIND, Entity.project_id == (view and view.project_id))
            ).all()
            shown = _load(session, ids[0]) if len(ids) == 1 else None
    finally:
        session.close()
    if shown is None:
        return {"liste": None, "n": 0, "total": 0, "texte": None, "suivant": None}
    return {
        "liste": shown.name,
        "n": shown.n,
        "total": len(shown.lines),
        "texte": shown.lines[shown.n - 1] if _visible and _current is not None else None,
        "suivant": shown.lines[shown.n] if shown.n < len(shown.lines) else None,
    }


def list_names(session: Session, project_id: int | None) -> list[dict]:
    query = select(Entity).where(Entity.kind == KIND).order_by(Entity.name)
    if project_id is not None:
        query = query.where(Entity.project_id == project_id)
    return [
        {"id": e.id, "name": e.name, "nombre": len(split(str((e.data or {}).get("texte") or "")))}
        for e in session.exec(query).all()
    ]
