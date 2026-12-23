"""Ce que les blocs de sortie de ce pack partagent : lire une valeur 0-255 depuis leur config
ou depuis le contexte du flow, lire la durée de fondu, et conclure des fondus joués ensemble.

Séparé des blocs eux-mêmes parce que `dmx_channels` et `dmx_roles` en ont besoin tous les deux
et qu'un bloc n'importe pas un autre bloc (un bloc est une unité qu'on peut supprimer seule).
"""

import asyncio


def resolve_value(entry: dict, ctx: dict) -> int:
    """`source: "fixed"` lit `value` (0-255) ; toute autre source nomme une clé du contexte
    (`v`, `x`, `y`…), lue en 0..1 puis mise à l'échelle 0-255."""
    source = entry.get("source", "fixed")
    if source == "fixed":
        return int(entry.get("value", 0))
    try:
        normalized = max(0.0, min(1.0, float(ctx.get(source, 0))))
    except (TypeError, ValueError):
        normalized = 0.0
    return round(normalized * 255)


def fade(config: dict) -> float:
    return float(config.get("fade") or 0)


def settle(results: list) -> None:
    """La fin de fondus joués ensemble (`gather(..., return_exceptions=True)`) : un périphérique repris
    en entier n'arrête pas les autres ; tous repris, le flow s'arrête là."""
    for result in results:
        if isinstance(result, Exception):
            raise result
    if results and all(isinstance(result, asyncio.CancelledError) for result in results):
        raise asyncio.CancelledError("fondu interrompu")
