from typing import TYPE_CHECKING

from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from .widget import Widget


def _empty_graph() -> dict:
    return {"nodes": [], "edges": []}


class BlockFlow(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    widget_id: int = Field(foreign_key="widget.id", unique=True)
    graph_data: dict = Field(default_factory=_empty_graph, sa_column=Column(JSON))

    widget: "Widget" = Relationship(back_populates="block_flow")
