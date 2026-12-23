"""Pack base : les briques qui ne parlent à aucun matériel — logique, appel HTTP, script,
couleur d'un widget, bascule d'état, GO séquentiel.

Aucune installation ne le retire : c'est aussi là qu'atterrit un bloc créé depuis l'éditeur
intégré.
"""

import asyncio

from sqlmodel import select

import extensions
import live
import runtime_state
from models import BlockFlow, Widget

from . import chronometre, router

_loop: asyncio.AbstractEventLoop | None = None


def _on_server_loop(coroutine) -> None:
    """Attend `coroutine`, depuis le fil de `view_shown`, sur la boucle du serveur. Écrire aux écrans d'un autre
    fil casse leur liaison si le serveur y écrit au même moment (BUG-129). Pas de serveur (tests) : une boucle à soi."""
    if _loop is not None and _loop.is_running():
        asyncio.run_coroutine_threadsafe(coroutine, _loop).result()
    else:
        asyncio.run(coroutine)


def _on_view_shown(session, view_id: int) -> None:
    """Un fader derrière une reprise douce montre la valeur en place, celle qu'il faudra rejoindre, et
    non la position du contrôleur, que le pack MIDI vient d'envoyer (`first=True`)."""
    flows = session.exec(select(BlockFlow).join(Widget).where(Widget.view_id == view_id)).all()
    for flow in flows:
        if any(node.get("type") == "soft_takeover" for node in flow.graph_data.get("nodes", [])):
            v = runtime_state.get("fader_value", None, "widget", flow.widget_id)
            if v is not None:
                message = {"type": "widget_value", "widget_id": flow.widget_id, "v": v, "from_block": True}
                _on_server_loop(live.broadcast(message))


def _show_check(report) -> None:
    """La vérification avant spectacle : une conduite ou un clavier désigne un pad par son numéro dans
    la vue, que seul ce pack sait lire. Une ligne de conduite sans pad est voulue (« Entracte »)."""
    for view in report.views:
        pads = {widget.local_no for widget in view.widgets}
        for widget in view.widgets:
            place = report.place(view, widget)
            for step in widget.style.get("passages") or []:
                pad = step.get("pad")
                if pad is not None and pad not in pads:
                    title = step.get("text") or "sans titre"
                    report.problem(f"Le passage « {title} » vise un pad supprimé (#{pad})", place)
            for key in widget.style.get("touches") or []:
                if key.get("pad") not in pads:
                    report.problem(f"La touche « {key.get('name')} » ne lance aucun pad", place)


def setup(app) -> None:
    extensions.on("show_check", _show_check)
    extensions.on("view_shown", _on_view_shown)
    if app is not None:
        app.include_router(router.router)


async def start() -> None:
    global _loop
    _loop = asyncio.get_running_loop()
    chronometre.load()
