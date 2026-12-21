from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ViewVersionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ViewVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    view_id: int
    name: str
    created_at: datetime
    widget_count: int
