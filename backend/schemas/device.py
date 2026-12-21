from pydantic import BaseModel, ConfigDict, Field



class DeviceCreate(BaseModel):
    name: str
    kind: str
    config: dict = Field(default_factory=dict)
    # default=1 : même confort que le default ORM (cf. models/device.py) — le frontend réel
    # envoie toujours project_id explicitement.
    project_id: int = 1


class DeviceUpdate(BaseModel):
    name: str | None = None
    config: dict | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str
    config: dict
    project_id: int
