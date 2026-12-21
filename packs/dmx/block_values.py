"""Ce que les blocs de sortie de ce pack partagent : lire une valeur 0-255 depuis leur config
ou depuis le contexte du flow, et lire la durée de fondu.

Séparé des blocs eux-mêmes parce que `dmx_channels` et `dmx_roles` en ont besoin tous les deux
et qu'un bloc n'importe pas un autre bloc (un bloc est une unité qu'on peut supprimer seule).
"""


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
