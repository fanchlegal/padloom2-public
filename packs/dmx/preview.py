"""La page « Mémoires » : voir une mémoire sur les projecteurs pendant qu'on la règle.

Contrairement à la table lumière, l'essai ne survit pas à la page : la liaison fermée (page quittée,
onglet fermé, ordinateur éteint), le serveur rend de lui-même la lumière d'avant. Une liaison = un
essai, avec ses propres valeurs d'avant.

Même règle de main que la table (`_fade_owner`) : le premier envoi venu d'ailleurs reprend ses canaux,
et l'essai ne les rend plus. Rien n'est marqué « touché », le mode aveugle n'est pas regardé.
"""

import asyncio
import logging

from fastapi import WebSocket
from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from models import Device

from . import grand_master, relance, table
from .api import DmxApi, _fade_owner
from .entities import Fixture

_logger = logging.getLogger(__name__)

Key = tuple[int, int]  # (device_id, canal)


class Preview:
    def __init__(self) -> None:
        # Sert aussi de jeton dans `_fade_owner` : qui prend un de ces canaux y lit la valeur d'avant.
        self._before: dict[Key, int] = {}
        self._shown: dict[Key, int] = {}

    async def show(self, session: Session, wanted: dict[Key, int]) -> None:
        """Montre exactement `wanted` : envoie ce qui change depuis la dernière fois, rend ce qui n'y est
        plus. Ne renvoie pas le reste : un canal repris par un pad lui reste tant qu'on n'y touche pas."""
        for key in [k for k in self._before if _fade_owner.get(k) is not self._before]:
            del self._before[key]
        sending: dict[int, dict[int, int]] = {}
        for key in self._shown.keys() - wanted.keys():
            if key in self._before:
                sending.setdefault(key[0], {})[key[1]] = self._before.pop(key)
                del _fade_owner[key]
        changed = {key: value for key, value in wanted.items() if self._shown.get(key) != value}
        asked = {device_id: table.asked(device_id) for device_id, _ in changed}
        for key, value in changed.items():
            # Pris en plein fondu ou effet, il revient là où il allait, pas à une valeur de passage.
            self._before.setdefault(key, _fade_owner.get(key, {}).get(key, asked[key[0]][key[1] - 1]))
            _fade_owner[key] = self._before
            sending.setdefault(key[0], {})[key[1]] = value
        self._shown = dict(wanted)
        failure: Exception | None = None
        for device_id, values in sending.items():
            device = session.get(Device, device_id)
            if device is None:
                continue  # supprimé depuis : la mémoire le cite encore, il n'y a rien à éclairer
            try:
                await DmxApi(session)._send_now(device, values)
            except Exception as exc:  # un boîtier débranché ne prive pas les autres
                failure = failure or exc
        if failure is not None:
            raise failure


class Order(BaseModel):
    """La mémoire telle qu'elle est à l'écran : device_id -> canal -> valeur."""

    canaux: dict[int, dict[relance.Channel, relance.Level]]


async def serve(ws: WebSocket, bind: object) -> None:
    await ws.accept()
    preview = Preview()

    async def show(wanted: dict[Key, int]) -> str:
        try:
            with Session(bind) as session:
                await preview.show(session, wanted)
        except Exception as exc:
            _logger.warning("Essai d'une mémoire : envoi impossible", exc_info=True)
            return f"Envoi impossible : {exc}"
        return ""

    try:
        while True:
            raw = await ws.receive_text()
            try:
                order = Order.model_validate_json(raw)
            except ValidationError:
                await ws.send_json({"erreur": "Ordre illisible : recharge la page", "general": grand_master.level()})
                continue
            error = await show({(d, c): v for d, values in order.canaux.items() for c, v in values.items()})
            await ws.send_json({"erreur": error, "general": grand_master.level()})
    except Exception:
        pass  # page fermée (`WebSocketDisconnect`, ou `RuntimeError` si elle part pendant un envoi)
    finally:
        # À l'abri d'une annulation (arrêt du serveur) : la lumière d'avant doit revenir en entier.
        await asyncio.shield(show({}))


def in_place(fixtures: list[Fixture]) -> list[dict]:
    """La lumière en place, sous la forme d'une mémoire : tous les canaux des projecteurs du projet,
    éteints compris, à la valeur demandée avant le général."""
    keys = {(f.device_id, f.base_channel + offset) for f in fixtures for offset in f.roles.values()}
    asked = {device_id: table.asked(device_id) for device_id, _ in keys}
    return [
        {"device_id": device_id, "channel": channel, "value": asked[device_id][channel - 1]}
        for device_id, channel in sorted(keys)
        if 1 <= channel <= 512
    ]
