"""Helper `pl.effects`. Déplacé depuis `blocks/pl.py` en R4."""

from sqlmodel import Session


class EffectApi:
    """Lance/arrête un effet DMX (cf. `effects.py`). Import local pour la même raison que `SequenceApi`."""

    def __init__(self, session: Session) -> None:
        self._session = session

    async def start(self, name: str, elements: list[tuple[int, int]], **params: object) -> None:
        from packs.dmx import effects

        await effects.start(name, elements, bind=self._session.get_bind(), **params)

    async def stop(self, name: str, restore: bool = True) -> bool:
        from packs.dmx import effects

        return await effects.stop(name, restore)

    async def stop_all(self, restore: bool = True) -> None:
        from packs.dmx import effects

        await effects.stop_all(restore)
