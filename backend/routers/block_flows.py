from fastapi import APIRouter, Depends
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


@router.get("/block-flow", response_model=BlockFlowRead)
def get_block_flow(widget_id: int, session: Session = Depends(get_session)) -> BlockFlow:
    return block_flows_service.get_or_create_block_flow(session, widget_id)


@router.put("/block-flow", response_model=BlockFlowRead)
def update_block_flow(
    widget_id: int, data: BlockFlowUpdate, session: Session = Depends(get_session)
) -> BlockFlow:
    return block_flows_service.update_block_flow(session, widget_id, data)


@router.post("/trigger", response_model=ExecutionLogOut)
async def trigger_widget(
    widget_id: int, body: TriggerRequest, session: Session = Depends(get_session)
) -> ExecutionLogOut:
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
    log = await run_flow(block_flow.graph_data, context, session)
    return ExecutionLogOut.model_validate(log)
