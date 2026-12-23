"""Submasters : le niveau (0..1) d'une scène, réglé par un fader, mélangé avec les autres — cf. DEC-68.

Chaque scène a un niveau ; la valeur d'un canal d'intensité est le PLUS HAUT des contributions
(valeur enregistrée × niveau) de toutes les scènes qui le contiennent (HTP), pour que deux scènes qui
partagent des projecteurs se mélangent au lieu de s'écraser. Un canal qui n'est pas de l'intensité
(mode, pan, tilt...) n'est pas mis à l'échelle : la dernière scène bougée le règle, tant que son niveau
est > 0. Les niveaux ne vivent qu'en mémoire (remis à zéro au redémarrage et par le panic).
"""

import logging

from . import entities as domain_entities

_logger = logging.getLogger(__name__)

# Rôles de fixture mis à l'échelle par le niveau. Un canal sans fixture patchée l'est aussi.
INTENSITY_ROLE_ORDER = ("dimmer", "red", "green", "blue", "white", "amber", "uv", "warm", "cold")
INTENSITY_ROLES = frozenset(INTENSITY_ROLE_ORDER)

_levels: dict[int, float] = {}

# Quelle mémoire chaque fader joue — l'assignation d'une console : une colonne de pads propose des
# mémoires, celui qu'on touche devient ce que le fader du dessous fait monter. Sans ça, un fader
# est cloué à une mémoire choisie au moment où on pose la vue.
_assigned: dict[int, int] = {}


def reset() -> None:
    _levels.clear()
    _assigned.clear()


def assigned(slot: int) -> int | None:
    return _assigned.get(slot)


async def assign(pl, slot: int, scene_id: int) -> None:
    """Donne cette mémoire au fader `slot`. Celle qu'il jouait est d'abord ramenée à zéro : sinon
    elle resterait mélangée à la sortie alors que plus aucun fader ne la tient (HTP), et on ne
    pourrait plus la faire redescendre."""
    previous = _assigned.get(slot)
    if previous is not None and previous != scene_id:
        try:
            await set_level(pl, previous, 0.0)
        except Exception:
            # Mémoire supprimée entre-temps, ou boîtier débranché : les autres sont redescendus, et le
            # fader doit quand même changer de mémoire.
            _logger.warning("mémoire %s : pas redescendue partout", previous, exc_info=True)
    _assigned[slot] = scene_id


def levels() -> dict[int, float]:
    return dict(_levels)


def _scene_values(session, scene_id: int) -> dict[tuple[int, int], int]:
    scene = domain_entities.scene(session, scene_id)
    if scene is None:
        raise ValueError(f"Scene {scene_id} introuvable")
    return {(e["device_id"], e["channel"]): e["value"] for e in scene.entries}


def _roles(session, keys: set[tuple[int, int]]) -> dict[tuple[int, int], str]:
    roles: dict[tuple[int, int], str] = {}
    devices = {device_id for device_id, _ in keys}
    for fixture in domain_entities.fixtures(session):
        if fixture.device_id not in devices:
            continue
        for role, offset in fixture.roles.items():
            roles[(fixture.device_id, fixture.base_channel + offset)] = role
    return roles


async def set_level(pl, scene_id: int, level: float) -> None:
    """Règle le niveau de la scène et envoie les canaux qu'elle touche. ValueError si elle n'existe pas.

    Un boîtier débranché ne prive pas les autres : son erreur n'est relevée qu'une fois tous servis (BUG-120)."""
    level = max(0.0, min(1.0, level))
    mine = _scene_values(pl.session, scene_id)
    if level > 0:
        _levels[scene_id] = level
    else:
        _levels.pop(scene_id, None)
    others = {other: _scene_values(pl.session, other) for other in _levels if other != scene_id}
    roles = _roles(pl.session, set(mine))

    frames: dict[int, dict[int, int]] = {}
    for key, raw in mine.items():
        if roles.get(key, "dimmer") in INTENSITY_ROLES:
            contributions = [raw * level] if level > 0 else []
            contributions += [values[key] * _levels[other] for other, values in others.items() if key in values]
            value = max(contributions, default=0)
        elif level > 0:
            value = raw
        else:
            continue  # canal qui n'est pas de l'intensité : on ne le remet pas à 0
        frames.setdefault(key[0], {})[key[1]] = max(0, min(255, round(value)))
    failure: Exception | None = None
    for device_id, frame in frames.items():
        try:
            await pl.dmx.send(device_id, frame)
        except Exception as exc:
            failure = failure or exc
    if failure is not None:
        raise failure
