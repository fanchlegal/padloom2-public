from typing import Awaitable, Callable

from sqlmodel import Session

from .types import BlockResult

# Le 4e paramètre ("fire") permet à un bloc de déclencher une sortie AVANT de
# retourner (ex. "on_start" pendant qu'un son joue encore) — la valeur de retour
# du handler reste la sortie déclenchée automatiquement à la fin, comme d'habitude.
FireFn = Callable[[str], Awaitable[None]]
Handler = Callable[[dict, dict, Session, FireFn], Awaitable[BlockResult]]

BLOCK_HANDLERS: dict[str, Handler] = {}


def register(kind: str) -> Callable[[Handler], Handler]:
    def decorator(fn: Handler) -> Handler:
        BLOCK_HANDLERS[kind] = fn
        return fn

    return decorator
