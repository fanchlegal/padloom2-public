"""Les adresses qui se marchent dessus. Le seul calcul du pack : la page *Projecteurs*, sa fiche
imprimée et *Vérifier avant le spectacle* affichent ces phrases telles quelles, et ne peuvent donc
pas se contredire.

Un projecteur occupe tout, de son canal de base à son dernier rôle, trous compris : l'appareil
écoute aussi les canaux qu'on n'a pas nommés.
"""

from itertools import combinations

from pydantic import BaseModel

from .entities import Fixture


class Alert(BaseModel):
    projecteurs: list[int]
    texte: str
    # Faux : même adresse et mêmes rôles, un groupe souvent voulu. À montrer, pas à corriger.
    a_corriger: bool


def _last(fixture: Fixture) -> int:
    return fixture.base_channel + max(map(int, fixture.roles.values()), default=0)


def _channels(first: int, last: int) -> str:
    return f"canal {first}" if first == last else f"canaux {first} à {last}"


def _names(group: list[Fixture]) -> str:
    *others, last = [f"« {f.name} »" for f in group]
    return f"{', '.join(others)} et {last}" if others else last


def alerts(fixtures: list[Fixture]) -> list[Alert]:
    """Ce qu'il faut corriger d'abord, puis les groupes. Les projecteurs d'un seul projet : deux
    spectacles patchés sur le même boîtier ne jouent pas ensemble."""
    groups: dict[tuple, list[Fixture]] = {}
    for f in sorted(fixtures, key=lambda f: (f.device_id or 0, f.base_channel, f.id)):
        groups.setdefault((f.device_id, f.base_channel, frozenset(f.roles.items())), []).append(f)

    conflicts = []
    # ponytail: toutes les paires, un périphérique n'a que 512 canaux.
    for a, b in combinations(groups.values(), 2):
        first = max(a[0].base_channel, b[0].base_channel)
        last = min(_last(a[0]), _last(b[0]), 512)  # au-delà, c'est l'alerte suivante
        if a[0].device_id == b[0].device_id and first <= last:
            who = " et ".join(f"{_names(g)} ({_channels(g[0].base_channel, _last(g[0]))})" for g in (a, b))
            shared = _channels(first, last)
            conflicts.append(
                Alert(
                    projecteurs=[f.id for f in a + b],
                    texte=f"{who} se partagent {'le' if first == last else 'les'} {shared}",
                    a_corriger=True,
                )
            )
    too_far = [
        Alert(
            projecteurs=[f.id for f in g],
            texte=f"{_names(g)} {'va' if len(g) == 1 else 'vont'} jusqu'au canal {_last(g[0])} : "
            "un périphérique DMX s'arrête à 512, le reste n'est pas envoyé",
            a_corriger=True,
        )
        for g in groups.values()
        if _last(g[0]) > 512
    ]
    same = [
        Alert(
            projecteurs=[f.id for f in g],
            texte=f"{_names(g)} ont la même adresse et les mêmes rôles "
            f"({_channels(g[0].base_channel, _last(g[0]))}) : ils reçoivent la même chose",
            a_corriger=False,
        )
        for g in groups.values()
        if len(g) > 1
    ]
    return conflicts + too_far + same
