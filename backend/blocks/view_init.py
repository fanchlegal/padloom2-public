"""Script d'initialisation d'une Vue (`View.init_script`) — exécuté une fois côté
serveur quand la Vue passe de 0 à 1 Player affiché (premier "hello" WS pour cette
vue, cf. routers/live.py). Même bac à sable que le bloc `script` (blocks/library/
script.py) : exec() direct, pas de flow ni de nœuds, juste `ctx`/`pl` exposés."""

import ast
import logging

from sqlmodel import Session

from models import View

from .pl import Pl

_logger = logging.getLogger("blocks.view_init")


async def run_init_script(session: Session, view: View) -> None:
    if not view.init_script:
        return
    ctx = {"view_id": view.id, "project_id": view.project_id}
    pl = Pl(session, view_id=view.id)
    try:
        compiled = compile(view.init_script, "<init_script>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        # En globals, pas en locals — sinon une fonction définie dans le script n'y voit
        # ni `pl` ni `ctx` (BUG-061).
        coro = eval(compiled, {"ctx": ctx, "pl": pl})
        if coro is not None:
            await coro
    except Exception:
        # Best-effort, comme le reste du "hello" (cf. .dev/BUGS.md BUG-025) : un
        # script d'init fautif ne doit jamais empêcher le Player de s'ouvrir.
        _logger.warning("init_script (vue=%s) échoué", view.id, exc_info=True)
