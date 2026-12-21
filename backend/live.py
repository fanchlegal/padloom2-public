"""Diffusion WebSocket temps réel vers les Players connectés — cf.
CAHIER_DES_CHARGES.md §6.5. Un seul canal, pas de file ni de retry : un client
déconnecté est simplement retiré de la liste au prochain envoi manqué.

Chaque connexion peut aussi déclarer quelle Vue elle affiche (message client
`{"type": "hello", "view_id": ...}`, envoyé par le Player à l'ouverture de sa
connexion) — cf. `active_view_ids()`, utilisé par `midi_dispatch.py` pour
scoper la résolution d'un appui physique aux Vues réellement affichées à
l'écran (plutôt qu'à une liaison contrôleur→vue distincte à maintenir à la
main), y compris plusieurs en même temps sur plusieurs écrans."""

from fastapi import WebSocket

_connections: set[WebSocket] = set()
_connection_views: dict[WebSocket, int] = {}


async def connect(websocket: WebSocket) -> None:
    await websocket.accept()
    _connections.add(websocket)


def disconnect(websocket: WebSocket) -> None:
    _connections.discard(websocket)
    _connection_views.pop(websocket, None)


def set_active_view(websocket: WebSocket, view_id: int) -> None:
    _connection_views[websocket] = view_id


def active_view_ids() -> set[int]:
    """Vues actuellement affichées par au moins un Player connecté. Ensemble
    vide si aucun Player n'a encore déclaré de vue (ex. déclenchement de test
    via l'API, sans aucun Player ouvert) — à traiter comme un repli permissif
    par l'appelant, pas comme "aucune vue active"."""
    return set(_connection_views.values())


async def broadcast(message: dict) -> None:
    dead: list[WebSocket] = []
    for websocket in _connections:
        try:
            await websocket.send_json(message)
        except Exception:
            dead.append(websocket)
    for websocket in dead:
        _connections.discard(websocket)
