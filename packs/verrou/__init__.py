"""Pack verrou : pendant le spectacle, refuse ce qui modifie et laisse jouer. Ni bloc ni widget.

Contre l'accident, pas contre quelqu'un : padloom2 n'a pas d'authentification, et n'importe quel
écran peut déverrouiller (DEC-172).
"""

from . import guard, router


def setup(app) -> None:
    if app is not None:
        app.add_middleware(guard.Guard)
        app.include_router(router.router)


async def start() -> None:
    guard.load()
