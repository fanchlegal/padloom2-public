import asyncio
import logging

from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

import live
from blocks import run_flow
from db import get_session
from models import BlockFlow
from schemas.block_flow import (
    BlockFlowRead,
    BlockFlowUpdate,
    ExecutionLogOut,
    TriggerRequest,
)
from services import block_flows as block_flows_service
from services.widgets import get_widget

router = APIRouter(prefix="/api/widgets/{widget_id}", tags=["block-flows"])
_logger = logging.getLogger(__name__)
_runs: set[asyncio.Task] = set()  # asyncio ne garde qu'une référence faible à ses tâches


async def _run_apart(graph_data: dict, context: dict, bind) -> None:
    """Joue un flow dont personne n'attend la fin, avec sa propre session : celle de la requête se
    ferme avec la réponse."""
    try:
        with Session(bind) as session:
            await run_flow(graph_data, context, session)
    except Exception:
        _logger.exception("Erreur dans le flow du widget %s", context["widget_id"])


@router.get("/block-flow", response_model=BlockFlowRead)
def get_block_flow(widget_id: int, session: Session = Depends(get_session)) -> BlockFlow:
    return block_flows_service.get_or_create_block_flow(session, widget_id)


@router.put("/block-flow", response_model=BlockFlowRead)
def update_block_flow(
    widget_id: int, data: BlockFlowUpdate, session: Session = Depends(get_session)
) -> BlockFlow:
    return block_flows_service.update_block_flow(session, widget_id, data)


@router.post("/trigger", response_model=ExecutionLogOut, responses={204: {"description": "Lancé (`wait` faux)"}})
async def trigger_widget(
    widget_id: int, body: TriggerRequest, session: Session = Depends(get_session)
) -> ExecutionLogOut | Response:
    widget = get_widget(session, widget_id)
    block_flow = block_flows_service.get_or_create_block_flow(session, widget_id)
    context = {
        **body.context,
        "widget_id": widget_id,
        "view_id": widget.view_id,
        "project_id": widget.view.project_id if widget.view else None,
        # Origine du déclenchement (clic Player, API, panneau "Tester"...) — même
        # nature d'appel dans les trois cas, cf. bloc `route_by_trigger_source`.
        # Placé après le spread de body.context : jamais falsifiable par l'appelant.
        "trigger_source": "http",
    }
    # Diffusé AVANT le flow : un pad de banque audio ne rend la main qu'à la fin du morceau (ou
    # quand un autre pad l'annule), le flash doit suivre l'appui, pas la fin du flow.
    await live.broadcast({"type": "widget_triggered", "widget_id": widget_id})
    # Un widget continu bougé à l'écran envoie `{"v": ...}` : les autres écrans suivent, et
    # l'enregistreur d'un pack l'entend comme un mouvement venu d'un contrôleur (DEC-151).
    if "v" in body.context:
        await live.broadcast({"type": "widget_value", "widget_id": widget_id, "v": body.context["v"]})
    if not body.wait:
        # Un écran n'attend pas : un navigateur ne garde que six requêtes ouvertes à la fois, et six sons
        # en cours retiendraient jusqu'à l'appui qui doit les couper (BUG-121).
        task = asyncio.create_task(_run_apart(block_flow.graph_data, context, session.get_bind()))
        _runs.add(task)
        task.add_done_callback(_runs.discard)
        return Response(status_code=204)
    log = await run_flow(block_flow.graph_data, context, session)
    return ExecutionLogOut.model_validate(log)
