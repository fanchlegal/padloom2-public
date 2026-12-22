"""Pack sauvegarde : une copie de la base au démarrage puis chaque jour, sans bloc ni widget."""

from . import loop


async def start() -> None:
    loop.start()


def stop() -> None:
    loop.stop()
