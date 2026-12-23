"""Grand master : un niveau général 0..1 appliqué à TOUT ce qui sort en DMX — GRANDMASTER-01.

Le geste de console le plus courant en spectacle : huit faders levés, et on baisse tout d'un
seul mouvement sans perdre ce qu'on avait monté.

Deux choses le distinguent d'un submaster (`submasters.py`) :

- il ne connaît aucune mémoire, il s'applique en sortie, après tout le reste (Programmeur,
  submasters, effets, rappels de scène) ;
- il faut donc retenir ce qui a été *demandé* avant mise à l'échelle, sinon on ne pourrait
  plus jamais remonter : une fois le fader à 0, la sortie ne contient plus aucune information.
  `_requested` est ce souvenir ; bouger le fader ré-émet ce qu'il contient.

Comme les submasters, seuls les canaux d'intensité sont mis à l'échelle : baisser le général ne
doit pas faire partir une lyre en butée (cf. `submasters.INTENSITY_ROLES`).
"""

from models import Device

from . import entities as domain_entities
from .submasters import INTENSITY_ROLES

_level: float = 1.0

# Ce que les blocs ont demandé pour chaque device, AVANT mise à l'échelle : device_id -> {canal: 0-255}.
_requested: dict[int, dict[int, int]] = {}

# Canaux à ne PAS mettre à l'échelle (pan, tilt, mode, strobe...), par device.
# ponytail: recalculé à chaque mouvement du fader, pas à chaque image — un patch modifié pendant que
# le général est baissé n'est pris en compte qu'au mouvement suivant. Même compromis que
# `submasters.set_level`, qui relit les fixtures à chaque appel.
_unscaled: dict[int, set[int]] = {}


def reset() -> None:
    """Remet le général à fond. Appelé par le panic : sinon tout resterait baissé après coup,
    sans que rien à l'écran ne dise pourquoi."""
    global _level
    _level = 1.0
    _requested.clear()
    _unscaled.clear()


def level() -> float:
    return _level


def apply(device_id: int, channel_values: dict[int, int]) -> dict[int, int]:
    """Mémorise ce qui est demandé et renvoie ce qu'il faut réellement envoyer.

    Sur le chemin de tous les envois DMX, effets compris (40 Hz) : à 100 % — le cas normal — il
    n'y a qu'une mise à jour de dictionnaire, aucun calcul par canal."""
    _requested.setdefault(device_id, {}).update(channel_values)
    if _level >= 1.0:
        return channel_values
    unscaled = _unscaled.get(device_id, frozenset())
    return {
        channel: value if channel in unscaled else round(value * _level)
        for channel, value in channel_values.items()
    }


def requested(device_id: int) -> dict[int, int]:
    """Ce qui a été demandé pour ce device, à pleine échelle. Les fondus partent de là plutôt que
    du buffer réellement envoyé : sinon, général baissé, ils interpoleraient depuis une valeur
    déjà atténuée vers une cible qui ne l'est pas, et le fondu serait faux."""
    return dict(_requested.get(device_id, {}))


def _refresh_unscaled(session) -> None:
    """Les canaux qui ne sont pas de l'intensité, relus depuis le patch. Un canal sans projecteur
    patché est traité comme de l'intensité (même convention que `submasters`).

    Un même canal peut être revendiqué par PLUSIEURS projecteurs — c'est le cas d'un patch où l'on
    branche l'un ou l'autre à la même adresse. On ne l'exclut que si AUCUN ne le voit comme de
    l'intensité : sinon un projecteur multi-fonctions (un laser : mode, pan, tilt…) gelait les
    canaux d'un projecteur de lumière posé à la même adresse, et le général n'avait plus aucun
    effet sur lui (BUG-056). Même défaut permissif que pour un canal non patché."""
    _unscaled.clear()
    intensity: dict[int, set[int]] = {}
    for fixture in domain_entities.fixtures(session):
        for role, offset in fixture.roles.items():
            channel = fixture.base_channel + offset
            target = intensity if role in INTENSITY_ROLES else _unscaled
            target.setdefault(fixture.device_id, set()).add(channel)
    for device_id, channels in intensity.items():
        if device_id in _unscaled:
            _unscaled[device_id] -= channels


def put_level(session, value: float) -> None:
    """Change le niveau sans rien envoyer : à l'appelant de le faire."""
    global _level
    _level = max(0.0, min(1.0, value))
    _refresh_unscaled(session)


async def set_level(pl, value: float) -> None:
    """Règle le niveau général et ré-envoie tout ce qui était demandé, pour que le geste se voie
    immédiatement — sans attendre qu'un bloc réécrive les canaux de lui-même.

    Sans prendre la main sur les canaux, ce que ferait `pl.dmx.send` : le général ne décide pas de
    leur valeur, un fondu ou un effet en cours doit continuer (BUG-101).

    Un boîtier débranché ne prive pas les autres : son erreur n'est relevée qu'une fois tous servis,
    pour que le bloc la signale toujours (BUG-119)."""
    put_level(pl.session, value)
    failure: Exception | None = None
    for device_id in list(_requested):
        device = pl.session.get(Device, device_id)
        if device is None:
            _requested.pop(device_id, None)  # Device supprimé entre-temps
            continue
        try:
            await pl.dmx._send_now(device, dict(_requested[device_id]))
        except Exception as exc:
            failure = failure or exc
    if failure is not None:
        raise failure
