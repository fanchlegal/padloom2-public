from pydantic import BaseModel, ConfigDict, Field


class BlockFlowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    widget_id: int
    graph_data: dict


class BlockFlowUpdate(BaseModel):
    graph_data: dict


class TriggerRequest(BaseModel):
    context: dict = Field(default_factory=dict)
    # Faux : répondre 204 dès que le flow est lancé, sans attendre sa fin ni rendre son journal.
    wait: bool = True


class ExecutionStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    node_id: str
    type: str
    handle: str | None = None
    error: str | None = None


class ExecutionLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    steps: list[ExecutionStepOut]
    context: dict
