"""La page « Table lumière » : essayer un canal, voir les 512 qui sortent, revenir en arrière.

Elle n'a pas d'envoi à elle : ses valeurs passent par `api.py`, donc par le général, les Players et
les LEDs. Comme un effet, elle prend la main sur les canaux qu'elle bouge (`_fade_owner`) : un fondu
ou un effet en cours les lui laisse, et le premier envoi venu d'ailleurs (mémoire, fader, `panic`)
les lui reprend. Elle ne rend donc que ce qui est encore à elle : revenir en arrière n'efface
jamais ce qu'un pad a envoyé depuis.

Une seule table pour tous les écrans, en mémoire. Fermer la page ne change rien à la lumière, et la
rouvrir retrouve de quoi revenir en arrière : une tablette qui se met en veille ne fait pas de noir.
Elle ne marque aucun canal « touché » et ignore le mode aveugle, comme le bloc `dmx_channels`.
"""

import asyncio
import logging
import time

from fastapi import WebSocket
from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from models import Device

from . import grand_master, relance, state, transport
from .api import DmxApi, _fade_owner

_logger = logging.getLogger(__name__)

PUSH_EVERY = 0.05
HEARTBEAT = 2.0  # sans rien de neuf : un silence plus long dit à la page que la liaison est morte

_OWNER: dict[tuple[int, int], int] = {}
_before: dict[tuple[int, int], int] = {}  # (device_id, canal) -> valeur demandée avant la table


def held() -> dict[int, dict[int, int]]:
    """Les canaux que la table tient encore, par device, avec leur valeur d'avant."""
    for key in [k for k in _before if _fade_owner.get(k) is not _OWNER]:
        del _before[key]
    by_device: dict[int, dict[int, int]] = {}
    for (device_id, channel), value in _before.items():
        by_device.setdefault(device_id, {})[channel] = value
    return by_device


def asked(device_id: int) -> list[int]:
    """Les 512 valeurs demandées, avant le général. Un canal jamais écrit vaut ce qui sort."""
    values = transport.get_channels(device_id)
    for channel, value in grand_master.requested(device_id).items():
        if 1 <= channel <= 512:
            values[channel - 1] = max(0, min(255, int(value)))
    return values


def _device(session: Session, device_id: int) -> Device:
    device = session.get(Device, device_id)
    if device is None:
        raise ValueError("ce périphérique n'existe plus")
    return device


async def move(session: Session, device_id: int, values: dict[int, int]) -> None:
    device = _device(session, device_id)
    held()  # oublie d'abord les canaux repris par d'autres : leur valeur d'avant n'est plus la bonne
    now = asked(device_id)
    for channel in values:
        key = (device_id, channel)
        # Pris en plein fondu ou effet, il revient là où il allait, pas à une valeur de passage.
        _before.setdefault(key, _fade_owner.get(key, _OWNER).get(key, now[channel - 1]))
        _fade_owner[key] = _OWNER
    await DmxApi(session)._send_now(device, values)


async def give_back(session: Session, device_id: int) -> None:
    device = _device(session, device_id)
    values = held().get(device_id)
    if not values:
        return
    for channel in values:
        del _before[(device_id, channel)], _fade_owner[(device_id, channel)]
    await DmxApi(session)._send_now(device, values)


def snapshot(device_id: int) -> dict:
    return {
        "sortie": transport.get_channels(device_id),
        "demande": asked(device_id),
        "tenus": {str(d): sorted(channels) for d, channels in held().items()},
        "general": grand_master.level(),
        "aveugle": state.is_blind(),
        "avant": relance.offered(),
    }


class Order(BaseModel):
    """Ce qu'une page envoie. `n` lui est renvoyé une fois l'ordre exécuté : jusque-là, elle garde
    son fader où le doigt l'a mis au lieu de suivre un état en retard."""

    n: int = 0
    canaux: dict[relance.Channel, relance.Level] = {}
    rendre: bool = False
    # Les lumières d'avant un redémarrage (`relance.py`) : la date de celle à remettre, ou tout écarter.
    remettre: float | None = None
    ecarter: bool = False


async def _obey(bind: object, device_id: int, order: Order) -> str:
    """Exécute l'ordre ; rend ce qui n'a pas marché, ou une chaîne vide."""
    try:
        # Une session par ordre : l'adresse du périphérique a pu changer entre-temps.
        with Session(bind) as session:
            if order.canaux:
                await move(session, device_id, order.canaux)
            if order.rendre:
                await give_back(session, device_id)
            if order.remettre is not None:
                await relance.put_back(session, order.remettre)
            if order.ecarter:
                relance.discard()
    except Exception as exc:  # boîtier USB débranché, périphérique supprimé…
        _logger.warning("Table lumière : envoi impossible", exc_info=True)
        return f"Envoi impossible : {exc}"
    return ""


async def serve(ws: WebSocket, device_id: int, bind: object) -> None:
    """Une page ouverte : l'état tout de suite, puis à chaque changement, au plus vingt fois par
    seconde. Une page lente saute des états, elle n'en accumule pas."""
    with Session(bind) as session:
        device = session.get(Device, device_id)
        if device is None or not device.kind.startswith("dmx"):
            await ws.close()
            return
    await ws.accept()
    done = {"recu": 0, "erreur": ""}

    async def push() -> None:
        sent: dict | None = None
        sent_at = 0.0
        while True:
            message = {**snapshot(device_id), **done}
            if message != sent or time.monotonic() - sent_at >= HEARTBEAT:
                await ws.send_json(message)
                sent, sent_at = message, time.monotonic()
            await asyncio.sleep(PUSH_EVERY)

    pusher = asyncio.create_task(push())
    try:
        while True:
            raw = await ws.receive_text()
            try:
                order = Order.model_validate_json(raw)
            except ValidationError:
                done["erreur"] = "Ordre illisible : recharge la page"
                continue
            done["erreur"] = await _obey(bind, device_id, order)
            done["recu"] = order.n
    except Exception:
        pass  # page fermée (`WebSocketDisconnect`, ou `RuntimeError` si elle part pendant un envoi)
    finally:
        pusher.cancel()
        await asyncio.gather(pusher, return_exceptions=True)
