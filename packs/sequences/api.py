"""Helper `pl.sequence` exposé aux scripts. Déplacé depuis `blocks/pl.py` en R4."""

from sqlmodel import Session


class SequenceApi:
    """Lance/arrête une séquence (cf. `sequence_engine.py`). Import local : ce module importe
    `blocks`, qui importe `pl` — un import en tête créerait un cycle."""

    def __init__(self, session: Session) -> None:
        self._session = session

    async def play(self, sequence_id: int, loop: bool = False, from_pos: float = 0.0) -> None:
        from packs.sequences import engine as sequence_engine
        from packs.sequences import service as sequences_service

        sequence = sequences_service.get_sequence(self._session, sequence_id)  # NotFoundError si inconnue
        await sequence_engine.play(sequences_service.to_run_dict(sequence), loop=loop, from_pos=from_pos)

    async def stop(self, sequence_id: int) -> bool:
        from packs.sequences import engine as sequence_engine

        return await sequence_engine.stop(sequence_id)

    async def pause(self, sequence_id: int) -> bool:
        from packs.sequences import engine as sequence_engine

        return await sequence_engine.pause(sequence_id)

    async def resume(self, sequence_id: int) -> bool:
        from packs.sequences import engine as sequence_engine

        return await sequence_engine.resume(sequence_id)
