"""Retrouver la lumière après un redémarrage du serveur.

La sortie DMX ne vit qu'en mémoire : redémarré, le serveur croit tout à zéro, et le premier envoi
éteint donc tout canal qu'il ne contient pas. La lumière est notée ici, à côté de la base, et la page
« Table lumière » propose de la remettre. Jamais tout seul : au démarrage, rien n'est envoyé.

On note ce qui est DEMANDÉ, et le général à part : la sortie est déjà atténuée, elle le serait deux
fois. Un canal en plein fondu est noté à son arrivée, un canal sous un effet à sa valeur d'avant,
comme le fait la table lumière : l'effet, lui, ne repart pas.

Le fichier contient la lumière en cours puis celles d'avant, la plus récente d'abord. Rien de ce qu'on
joue après un redémarrage n'efface donc une lumière proposée. Il en faut plusieurs : si l'on continue
sans répondre et que le serveur retombe une heure plus tard, c'est la dernière qu'on voudra, pas celle
de la première panne.
"""

import asyncio
import logging
import os
import threading
import time
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, TypeAdapter
from sqlmodel import Session

from models import Device

from . import faders, grand_master
from .api import DmxApi, _fade_owner

_logger = logging.getLogger(__name__)

EVERY = 1.0  # ce qu'une coupure peut faire perdre
# Sans changement, le fichier est réécrit quand même : sa date doit dire quand cette lumière sortait
# encore, pas quand on l'a réglée. Une scène qui dure une heure ne doit pas paraître vieille d'une heure.
REDATE = 60.0
KEEP = 5  # éteindre sans faire le noir laisse une lumière de plus chaque soir

Channel = Annotated[int, Field(ge=1, le=512)]
Level = Annotated[int, Field(ge=0, le=255)]
Asked = dict[int, dict[int, int]]


class Light(BaseModel):
    date: float  # heure murale, la seule qui survive à un redémarrage ; sert aussi à la désigner
    general: Annotated[float, Field(ge=0, le=1)]
    univers: dict[int, dict[Channel, Level]]  # par device ; un canal absent vaut 0


_File = TypeAdapter(list[Light])

_before: list[Light] = []
_task: asyncio.Task | None = None
_lock = threading.Lock()  # l'arrêt peut écrire pendant qu'un fil finit d'écrire
_written: tuple[object, float] = (None, 0.0)  # ce que contient le fichier, et quand il a été écrit


def _file() -> Path | None:
    """À côté de la base. `None` si elle n'est pas un fichier : rien ne survit alors au redémarrage."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve().parent / "lumiere.json"


def _asked() -> Asked:
    """Ce que chaque univers déjà réglé doit donner, sans les zéros."""
    found: Asked = {}
    for device_id, values in grand_master._requested.items():
        lit = found[device_id] = {}
        for channel, value in values.items():
            key = (device_id, channel)
            try:
                level = max(0, min(255, int(_fade_owner.get(key, {}).get(key, value))))
                if level and 1 <= channel <= 512:
                    lit[channel] = level
            except (TypeError, ValueError, OverflowError):
                pass  # un script a demandé autre chose qu'un nombre : ce canal n'est pas sorti non plus
    return found


def _write(file: Path, lights: list[Light]) -> None:
    with _lock:
        draft = file.with_suffix(".tmp")
        with draft.open("wb") as out:
            out.write(_File.dump_json(lights))
            out.flush()
            os.fsync(out.fileno())  # sans lui, une coupure de courant peut laisser le renommage et pas le contenu
        os.replace(draft, file)


def _to_write() -> list[Light] | None:
    """Ce que le fichier devrait contenir, ou `None` s'il n'y a rien à y changer."""
    global _written
    asked, general, now = _asked(), grand_master.level(), time.time()
    content = (asked, general, [light.date for light in _before])
    old, at = _written
    # `now < at` : on a reculé l'heure de l'ordinateur.
    if content == old and not (any(asked.values()) and not at <= now < at + REDATE):
        return None
    _written = (content, now)
    # Rien n'a encore été réglé depuis le démarrage : pas de lumière en cours à ajouter.
    current = [Light.model_construct(date=now, general=general, univers=asked)] if asked else []
    return current + _before


async def _loop(file: Path) -> None:
    global _written
    failing = False
    while True:
        await asyncio.sleep(EVERY)
        try:
            lights = _to_write()
            if lights is not None:
                await asyncio.to_thread(_write, file, lights)
            failing = False
        except Exception as exc:
            _written = (None, 0.0)  # à retenter au prochain tour
            if not failing:
                _logger.error("Lumière en cours impossible à noter dans %s : %s", file, exc)
            failing = True


def load(file: Path) -> None:
    global _written
    _before.clear()
    try:
        lights = _File.validate_json(file.read_bytes())
    except FileNotFoundError:
        lights = []
    except (OSError, ValueError):
        _logger.warning("Lumière d'avant le redémarrage illisible : %s", file, exc_info=True)
        lights = []
    # Un noir n'a rien à remettre.
    _before.extend([light for light in lights if any(light.univers.values())][:KEEP])
    _written = ((_asked(), grand_master.level(), [light.date for light in _before]), time.time())


def start() -> None:
    global _task
    file = _file()
    if _task is None and file is not None:
        load(file)
        _task = asyncio.get_running_loop().create_task(_loop(file))


def stop() -> None:
    """Arrêt normal : la dernière seconde n'est pas perdue."""
    global _task
    file = _file()
    if _task is None or file is None:
        return
    _task.cancel()
    _task = None
    lights = _to_write()
    if lights is not None:
        _write(file, lights)


def offered() -> list[dict]:
    """Les lumières qu'on peut remettre, la plus récente d'abord."""
    return [
        {"date": light.date, "canaux": sum(map(len, light.univers.values())), "general": light.general}
        for light in _before
    ]


def discard() -> None:
    _before.clear()


async def put_back(session: Session, date: float) -> None:
    """Remet cette lumière, tous périphériques ensemble, comme un envoi ordinaire. Un univers qu'elle
    contient redevient ce qu'il était, canaux éteints compris ; un autre garde ce qu'il a."""
    light = next((light for light in _before if light.date == date), None)
    if light is None:
        return  # double appui, ou déjà remise depuis un autre écran
    grand_master.put_level(session, light.general)
    api = DmxApi(session)
    failed, found = [], False
    for device_id in {*light.univers, *grand_master._requested}:
        device = session.get(Device, device_id)
        if device is None:
            continue  # supprimé entre-temps
        try:
            if device_id in light.univers:
                found = True
                frame = {channel: light.univers[device_id].get(channel, 0) for channel in range(1, 513)}
                await api.send(device_id, frame)
            else:
                await api._send_now(device, grand_master.requested(device_id))  # le général a pu changer
        except Exception as exc:  # boîtier USB débranché : les autres sont servis quand même
            _logger.warning("Lumière d'avant : envoi impossible sur %s", device.name, exc_info=True)
            failed.append(f"« {device.name} » ({exc})")
    await faders.show(session)
    if failed:
        raise ValueError(f"{', '.join(failed)}. Cette lumière reste proposée")
    if not found:
        raise ValueError("les périphériques de cette lumière n'existent plus")
    if light in _before:
        _before.remove(light)
