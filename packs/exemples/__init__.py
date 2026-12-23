"""Pack exemples : un projet à ouvrir et à démonter, ajouté aux installations neuves. Ni bloc ni widget."""

from . import premier_lancement


async def start() -> None:
    from db import engine

    premier_lancement.run(engine)
