"""Effets DMX : un ou plusieurs canaux animés en continu (sinus, chenillard...) — cf. DEC-67.

Un effet est une tâche de fond à 20 Hz (comme un fondu), repérée par un nom : relancer le même nom
remplace l'effet. Il partage avec les fondus la propriété des canaux (`pl._fade_owner`) : tout autre
envoi sur un de ses canaux (bloc Sortie DMX, fondu, autre effet) lui en prend la main, et un effet qui
n'a plus aucun canal s'arrête seul ; `panic` vide cette table. Un effet qui se termine (arrêt ou
durée écoulée) rend la valeur d'avant son lancement, sauf demande contraire.
"""

import asyncio
import logging
import math
import random
import re
import time
from dataclasses import dataclass, field

from sqlmodel import Session

from . import grand_master
from .api import send_to_device
from .api import FADE_STEP, _fade_owner
from models import Device
from packs.dmx import transport as dmx

_logger = logging.getLogger("effects")

# "hold" (valeur constante `hi`) sert au highlight ; le bloc Effet ne l'expose pas.
SHAPES = ("sine", "triangle", "square", "chase", "random", "hold")
MIN_PERIOD = 0.05
# Un boîtier débranché n'est réessayé qu'une fois par seconde : rouvrir son port à chaque image
# pourrait ralentir l'effet sur les autres.
RETRY = 1.0


def parse_channels(text: object) -> list[int]:
    """« 1, 3-5 » -> [1, 3, 4, 5] ; ValueError sur tout autre contenu."""
    channels: list[int] = []
    for part in str(text or "").split(","):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
        if match is None:
            raise ValueError(f"Canaux illisibles : « {part} »")
        first, last = int(match.group(1)), int(match.group(2) or match.group(1))
        channels.extend(range(first, last + 1) if first <= last else range(first, last - 1, -1))
    return channels


class _Noise:
    """Valeurs aléatoires lissées : interpolation linéaire entre deux tirages successifs, une suite
    par élément (chaque projecteur scintille de son côté)."""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self._state: dict[int, tuple[int, float, float]] = {}

    def at(self, index: int, x: float) -> float:
        step = math.floor(x)
        state = self._state.get(index)
        if state is None or step < state[0] or step > state[0] + 1:
            state = (step, self._rng.random(), self._rng.random())
        elif step == state[0] + 1:
            state = (step, state[2], self._rng.random())
        self._state[index] = state
        return state[1] + (state[2] - state[1]) * (x - step)


def sample(
    shape: str,
    t: float,
    index: int,
    count: int,
    *,
    period: float,
    spread: float,
    width: float,
    lo: float,
    hi: float,
    noise: _Noise,
) -> float:
    """Valeur (entre `lo` et `hi`) de l'élément `index` sur `count`, `t` secondes après le lancement.
    `spread` (0..1) décale les éléments dans le cycle ; `width` = nombre d'éléments allumés d'un chenillard."""
    if shape == "chase":
        step = math.floor(t / period * count)  # un pas par élément, `width` éléments allumés à partir de lui
        level = 1.0 if (index - step) % count < width else 0.0
    else:
        x = t / period + spread * index / count
        frac = x % 1.0
        if shape == "hold":
            level = 1.0
        elif shape == "random":
            level = noise.at(index, x)
        elif shape == "triangle":
            level = 1 - abs(2 * frac - 1)
        elif shape == "square":
            level = 1.0 if frac < 0.5 else 0.0
        else:  # sine
            level = 0.5 - 0.5 * math.cos(2 * math.pi * frac)
    return lo + (hi - lo) * level


@dataclass
class _Effect:
    name: str
    owner: int | None  # id de la séquence qui l'a lancé : l'arrêter (ou se déplacer dedans) l'arrête
    elements: list[tuple[int, int]]  # (device_id, canal), dans l'ordre du chenillard
    initial: dict[tuple[int, int], int]
    restore: bool
    bind: object
    token: dict[tuple[int, int], int] = field(default_factory=dict)  # cf. `_fade_owner`
    task: asyncio.Task | None = None
    released: bool = False


_running: dict[str, _Effect] = {}


def _owned(effect: _Effect) -> list[tuple[int, int]]:
    return [e for e in effect.elements if _fade_owner.get(e) is effect.token]


async def _release(effect: _Effect, restore: bool) -> None:
    """Rend les canaux qu'il possède encore (avec leur valeur d'avant si `restore`) ; idempotent."""
    if effect.released:
        return
    effect.released = True
    owned = _owned(effect)
    if restore and owned:
        by_device: dict[int, dict[int, int]] = {}
        for device_id, channel in owned:
            by_device.setdefault(device_id, {})[channel] = effect.initial[(device_id, channel)]
        try:
            with Session(effect.bind) as session:
                for device_id, frame in by_device.items():
                    device = session.get(Device, device_id)
                    if device is None:
                        continue
                    try:
                        await send_to_device(device, frame, session)
                    except Exception:  # boîtier débranché : les autres retrouvent quand même leur valeur
                        _logger.warning("effet %s : « %s » non restitué", effect.name, device.name, exc_info=True)
        except Exception:
            _logger.warning("effet %s : valeurs d'avant non restituées", effect.name, exc_info=True)
    for element in owned:
        del _fade_owner[element]
    if _running.get(effect.name) is effect:
        del _running[effect.name]


async def _loop(effect: _Effect, shape: str, params: dict) -> None:
    noise = _Noise(random.Random())
    started = time.monotonic()
    retry_at: dict[int, float] = {}  # périphériques dont un envoi a échoué
    try:
        with Session(effect.bind) as session:
            devices = {d: session.get(Device, d) for d, _ in effect.elements}
            while True:
                t = time.monotonic() - started
                if params["duration"] and t >= params["duration"]:
                    break
                frames: dict[int, dict[int, int]] = {}
                for index, element in enumerate(effect.elements):
                    if _fade_owner.get(element) is not effect.token:
                        continue
                    value = sample(shape, t, index, len(effect.elements), noise=noise, **params["sample"])
                    frames.setdefault(element[0], {})[element[1]] = max(0, min(255, round(value)))
                if not frames:
                    await _release(effect, False)  # tous ses canaux ont été repris
                    return
                for device_id, frame in frames.items():
                    if t < retry_at.get(device_id, 0.0):
                        continue
                    try:
                        await send_to_device(devices[device_id], frame, session)
                    except Exception:
                        if device_id not in retry_at:  # une seule fois par effet, pas à chaque essai
                            _logger.warning(
                                "effet %s : envoi impossible sur le périphérique %s, réessayé chaque seconde",
                                effect.name, device_id, exc_info=True,
                            )
                        retry_at[device_id] = t + RETRY
                await asyncio.sleep(FADE_STEP)
        await _release(effect, effect.restore)
    except asyncio.CancelledError:
        raise  # `stop` s'occupe de la restitution
    except Exception:
        _logger.warning("effet %s interrompu", effect.name, exc_info=True)
        await _release(effect, False)


async def start(
    name: str,
    elements: list[tuple[int, int]],
    *,
    bind: object,
    shape: str = "sine",
    period: float = 2.0,
    lo: float = 0,
    hi: float = 255,
    spread: float = 0.0,
    width: float = 1,
    duration: float = 0.0,
    restore: bool = True,
    owner: int | None = None,
) -> None:
    """Lance (ou remplace) l'effet `name`. `bind` : l'engine DB, pour les sessions de la tâche de fond.
    `duration` 0 = jusqu'à `stop`. Lève ValueError si les paramètres ou les devices sont invalides."""
    if shape not in SHAPES:
        raise ValueError(f"Forme d'effet inconnue : {shape}")
    elements = list(dict.fromkeys(elements))
    if not elements:
        raise ValueError("Aucun canal à animer")
    if any(not 1 <= channel <= 512 for _, channel in elements):
        raise ValueError("Canal DMX hors de 1-512")
    with Session(bind) as session:
        for device_id in {d for d, _ in elements}:
            device = session.get(Device, device_id)
            if device is None or not device.kind.startswith("dmx"):
                raise ValueError(f"Device {device_id} introuvable ou n'est pas un device DMX")

    await stop(name)  # relancer un effet rend d'abord ses valeurs d'avant : pas de dérive
    initial = {(d, c): dmx.get_channels(d)[c - 1] for d, c in elements}
    if grand_master.level() < 1:
        # La valeur demandée, pas celle qui sort : le général l'atténuerait une seconde fois (BUG-102).
        initial = {(d, c): grand_master.requested(d).get(c, out) for (d, c), out in initial.items()}
    effect = _Effect(name, owner, elements, initial, restore, bind)
    if restore:
        effect.token.update(initial)
    for element in elements:
        _fade_owner[element] = effect.token
    params = {
        "duration": max(0.0, duration),
        "sample": {
            "period": max(MIN_PERIOD, period),
            "spread": max(0.0, min(1.0, spread)),
            "width": max(1.0, width),
            "lo": lo,
            "hi": hi,
        },
    }
    _running[name] = effect
    effect.task = asyncio.get_running_loop().create_task(_loop(effect, shape, params))


async def _stop(effect: _Effect, restore: bool) -> None:
    if effect.task is not None:
        effect.task.cancel()
        await asyncio.gather(effect.task, return_exceptions=True)
    await _release(effect, restore)


async def stop(name: str, restore: bool = True) -> bool:
    effect = _running.get(name)
    if effect is None:
        return False
    await _stop(effect, restore)
    return True


async def stop_all(restore: bool = True) -> None:
    for effect in list(_running.values()):
        await _stop(effect, restore)


async def stop_owned(owner: int, restore: bool = True) -> None:
    for effect in [e for e in _running.values() if e.owner == owner]:
        await _stop(effect, restore)
