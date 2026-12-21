"""Exécution d'une macro : le script Python gardé sous un nom dans `Entity(kind="macro")`.

Même bac à sable que le bloc `script` et que le script d'init d'une vue (`blocks/view_init.py`) :
`exec()` direct, sans sandbox — outil local de confiance, cf. `.dev/DECISIONS.md` DEC-01.
`PyCF_ALLOW_TOP_LEVEL_AWAIT` pour qu'on puisse écrire `await pl.wait(1)` sans cérémonie.

La différence avec ces deux-là : une macro est lancée **à la main depuis l'interface**, donc son
résultat doit revenir à l'écran. D'où la capture de `print()` et le numéro de ligne fautive : un
script qui pose 180 widgets échoue tôt ou tard, et « ça n'a pas marché » ne suffit pas.
"""

import ast
import contextlib
import io
import traceback
from typing import Any

from sqlmodel import Session

from blocks.pl import Pl
import live
from entity_sources import MACRO
from errors import NotFoundError
from models import Entity

FILENAME = "<macro>"


def get_macro(session: Session, macro_id: int) -> Entity:
    macro = session.get(Entity, macro_id)
    if macro is None or macro.kind != MACRO:
        raise NotFoundError("Macro", macro_id)
    return macro


def _error(exc: Exception) -> str:
    """Le type, le message, et la ligne du script — pas celle du noyau. La dernière frame du
    traceback qui vient de la macro est la bonne ; une SyntaxError, elle, n'a pas de frame et
    porte son numéro directement."""
    frames = traceback.extract_tb(exc.__traceback__)
    line = next((f.lineno for f in reversed(frames) if f.filename == FILENAME), None)
    line = line or getattr(exc, "lineno", None)
    where = f" (ligne {line})" if line else ""
    # `.msg` sur une SyntaxError : `str(exc)` y répéterait le fichier et la ligne qu'on vient
    # de mettre en tête. Les autres exceptions n'en ont pas et repassent par `str`.
    message = getattr(exc, "msg", None) or exc
    return f"{type(exc).__name__}{where} : {message}"


async def _announce(view_ids: set[int]) -> None:
    """Prévient les écrans ouverts que ces vues ont changé de structure. À eux de décider :
    le Player recharge, l'éditeur propose de recharger plutôt que d'écraser une édition en
    cours. Rien ne garantit qu'un écran écoute — c'est un message, pas une synchronisation."""
    if view_ids:
        await live.broadcast({"type": "view_reload", "view_ids": sorted(view_ids)})


async def run_macro(session: Session, macro_id: int) -> dict[str, Any]:
    """Lance la macro et rend `{ok, output, error}`. Ne lève pas sur une macro fautive : c'est
    un résultat à afficher, pas une erreur d'API — seule une macro introuvable est un 404."""
    macro = get_macro(session, macro_id)
    code = str(macro.data.get("code") or "")
    # Le projet de la macro, pas celui de la vue courante (il n'y en a pas) : c'est lui que
    # `pl.create_view()` prend par défaut.
    pl = Pl(session, project_id=macro.project_id)
    ctx: dict[str, Any] = {"project_id": macro.project_id, "macro_id": macro.id}
    captured = io.StringIO()
    try:
        compiled = compile(code, FILENAME, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        with contextlib.redirect_stdout(captured):
            # En globals, pas en locals : une macro de 300 lignes se découpe en fonctions,
            # et une fonction ne voit que les globals de son module (BUG-061).
            coro = eval(compiled, {"ctx": ctx, "pl": pl})
            if coro is not None:
                await coro
        await _announce(pl.touched_views)
    except Exception as exc:
        # Le rollback est indispensable : une macro qui échoue à mi-parcours laisse la session
        # dans un état où plus aucune écriture ne passe, et la requête suivante hériterait de
        # l'échec. Ce qui a déjà été commité, en revanche, reste — une macro n'est pas une
        # transaction, c'est une suite d'appels d'API.
        session.rollback()
        # Ce qui a été commité avant l'erreur est bien en base : les écrans qui l'affichent
        # doivent le savoir, même si la macro s'est arrêtée en chemin.
        await _announce(pl.touched_views)
        return {"ok": False, "output": captured.getvalue(), "error": _error(exc)}
    return {"ok": True, "output": captured.getvalue(), "error": None}
