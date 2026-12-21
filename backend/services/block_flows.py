from sqlmodel import Session, select

import extensions
from models import BlockFlow
from schemas.block_flow import BlockFlowUpdate
from services.widgets import get_widget


def get_or_create_block_flow(session: Session, widget_id: int) -> BlockFlow:
    get_widget(session, widget_id)  # 404 propre si le widget n'existe pas
    block_flow = session.exec(select(BlockFlow).where(BlockFlow.widget_id == widget_id)).first()
    if block_flow is None:
        block_flow = BlockFlow(widget_id=widget_id)
        session.add(block_flow)
        session.commit()
        session.refresh(block_flow)
    return block_flow


def update_block_flow(session: Session, widget_id: int, data: BlockFlowUpdate) -> BlockFlow:
    block_flow = get_or_create_block_flow(session, widget_id)
    block_flow.graph_data = data.graph_data
    session.add(block_flow)
    session.commit()
    session.refresh(block_flow)
    # Un pack qui tient un index sur les blocs (les adresses OSC écoutées) doit le refaire.
    extensions.emit("flow_changed", session, widget_id)
    return block_flow
