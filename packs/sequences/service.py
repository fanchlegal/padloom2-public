"""Séquences : timeline de blocs positionnés dans le temps (DEC-58).

Depuis R3 une séquence est une ligne d'`entity` de kind "sequence" (`data = {tracks, blocks}`) :
elle n'a plus de table à elle. Elle garde en revanche son propre routeur et son éditeur — une
timeline n'est pas un formulaire, et le CRUD générique d'entités ne saurait pas la rendre. Le
tout descend dans `packs/sequences/` à la tâche R4.
"""

from sqlmodel import Session

from . import entities as sequence_entities
from errors import InvalidSequenceError, NotFoundError
from models import Entity
from packs.sequences.schemas import SequenceBlock, SequenceCreate, SequenceTrack, SequenceUpdate, _check_references

Sequence = sequence_entities.Sequence


def resolve_timing(blocks: list[dict]) -> list[dict]:
    """Copie des blocs avec `start` recalculé pour les blocs `relative` (fin du bloc `relative_to`
    + `relative_offset`, jamais avant 0). Lève `InvalidSequenceError` sur un bloc inconnu ou une
    dépendance circulaire."""
    by_id = {b["id"]: b for b in blocks}
    resolved: dict[str, float] = {}

    def start_of(block_id: str, path: tuple[str, ...]) -> float:
        if block_id in resolved:
            return resolved[block_id]
        if block_id in path:
            raise InvalidSequenceError(f"Dépendance circulaire : {' -> '.join((*path, block_id))}")
        block = by_id.get(block_id)
        if block is None:
            raise InvalidSequenceError(f"Bloc {block_id!r} inconnu")
        if block.get("timing_mode") == "relative":
            parent = by_id.get(block.get("relative_to"))
            if parent is None:
                raise InvalidSequenceError(f"Bloc {block_id} : relative_to {block.get('relative_to')!r} inconnu")
            parent_end = start_of(parent["id"], (*path, block_id)) + parent.get("duration", 0.0)
            resolved[block_id] = max(0.0, parent_end + block.get("relative_offset", 0.0))
        else:
            resolved[block_id] = block.get("start", 0.0)
        return resolved[block_id]

    return [{**b, "start": start_of(b["id"], ())} for b in blocks]


def total_duration(blocks: list[dict]) -> float:
    return max((b["start"] + b.get("duration", 0.0) for b in blocks), default=0.0)


def to_run_dict(sequence: Sequence) -> dict:
    return {
        "id": sequence.id,
        "project_id": sequence.project_id,
        "name": sequence.name,
        "tracks": sequence.tracks,
        "blocks": sequence.blocks,
    }


def _row(session: Session, sequence_id: int) -> Entity:
    entity = sequence_entities.row(session, "sequence", sequence_id)
    if entity is None:
        raise NotFoundError("Sequence", sequence_id)
    return entity


def _save(session: Session, entity: Entity) -> Sequence:
    session.add(entity)
    session.commit()
    session.refresh(entity)
    return Sequence.of(entity)


def list_sequences(session: Session, project_id: int) -> list[Sequence]:
    return sequence_entities.sequences(session, project_id)


def get_sequence(session: Session, sequence_id: int) -> Sequence:
    return Sequence.of(_row(session, sequence_id))


def create_sequence(session: Session, data: SequenceCreate) -> Sequence:
    payload = data.model_dump()
    entity = Entity(
        kind="sequence",
        name=payload["name"],
        project_id=payload.get("project_id"),
        data={"tracks": payload["tracks"], "blocks": resolve_timing(payload["blocks"])},
    )
    return _save(session, entity)


def update_sequence(session: Session, sequence_id: int, data: SequenceUpdate) -> Sequence:
    entity = _row(session, sequence_id)
    changes = data.model_dump(exclude_unset=True)
    payload = dict(entity.data)
    if "tracks" in changes or "blocks" in changes:
        tracks = changes.get("tracks", payload.get("tracks") or [])
        blocks = changes.get("blocks", payload.get("blocks") or [])
        try:
            _check_references([SequenceTrack(**t) for t in tracks], [SequenceBlock(**b) for b in blocks])
        except ValueError as exc:
            raise InvalidSequenceError(str(exc)) from exc
        payload["tracks"] = tracks
        payload["blocks"] = resolve_timing(blocks)
    if "name" in changes:
        entity.name = changes["name"]
    if "project_id" in changes:
        entity.project_id = changes["project_id"]
    entity.data = payload
    return _save(session, entity)


def duplicate_sequence(session: Session, sequence_id: int) -> Sequence:
    source = _row(session, sequence_id)
    copy = Entity(
        kind="sequence",
        name=f"{source.name} (copie)",
        project_id=source.project_id,
        data=dict(source.data),
    )
    return _save(session, copy)


def delete_sequence(session: Session, sequence_id: int) -> None:
    session.delete(_row(session, sequence_id))
    session.commit()
