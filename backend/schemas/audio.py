from pydantic import BaseModel


class AudioDeviceOut(BaseModel):
    index: int
    name: str
    is_default: bool


class OutputDeviceState(BaseModel):
    device: int | str | None = None


class AudioFileEntry(BaseModel):
    name: str
    path: str
    is_dir: bool


class AudioFilesListing(BaseModel):
    base: str
    current: str
    parent: str | None
    entries: list[AudioFileEntry]


class AudioSeekRequest(BaseModel):
    channel: str
    seconds: float
