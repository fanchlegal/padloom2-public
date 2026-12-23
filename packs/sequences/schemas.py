from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SequenceTrack(BaseModel):
    id: str
    name: str = ""
    muted: bool = False
    color: str | None = None


class SequenceBlock(BaseModel):
    id: str
    track_id: str
    name: str = ""
    timing_mode: Literal["absolute", "relative"] = "absolute"
    # Pour un bloc `relative`, `start` est ignoré en entrée et recalculé (fin de `relative_to` + offset).
    start: float = Field(default=0.0, ge=0)
    duration: float = Field(default=0.0, ge=0)
    relative_to: str | None = None
    relative_offset: float = 0.0
    type: str  # kind d'un bloc de la bibliothèque (dmx_channels, audio_output...)
    config: dict = Field(default_factory=dict)


def _check_references(tracks: list[SequenceTrack], blocks: list[SequenceBlock]) -> None:
    track_ids = {t.id for t in tracks}
    if len(track_ids) != len(tracks):
        raise ValueError("Ids de piste dupliqués")
    block_ids = {b.id for b in blocks}
    if len(block_ids) != len(blocks):
        raise ValueError("Ids de bloc dupliqués")
    for block in blocks:
        if block.track_id not in track_ids:
            raise ValueError(f"Bloc {block.id} : piste {block.track_id} inconnue")
        if block.timing_mode == "relative" and block.relative_to not in block_ids:
            raise ValueError(f"Bloc {block.id} : relative_to {block.relative_to!r} inconnu")


class SequenceCreate(BaseModel):
    name: str
    tracks: list[SequenceTrack] = Field(default_factory=list)
    blocks: list[SequenceBlock] = Field(default_factory=list)
    project_id: int = 1

    @model_validator(mode="after")
    def _validate(self) -> "SequenceCreate":
        _check_references(self.tracks, self.blocks)
        return self


class SequenceUpdate(BaseModel):
    name: str | None = None
    tracks: list[SequenceTrack] | None = None
    blocks: list[SequenceBlock] | None = None


class SequenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    tracks: list[SequenceTrack]
    blocks: list[SequenceBlock]
    project_id: int


class SequencePlay(BaseModel):
    loop: bool = False
    from_pos: float = Field(default=0.0, ge=0)


class SequenceSeek(BaseModel):
    position: float = Field(ge=0)


class SequenceStatus(BaseModel):
    running: bool
    paused: bool = False
    position: float = 0.0
    total_duration: float = 0.0
    loop: bool = False
