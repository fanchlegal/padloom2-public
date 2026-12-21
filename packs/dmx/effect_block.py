"""Ce que les deux blocs d'effet partagent : leurs réglages d'animation et leur lancement.

`effect_fixtures` et `effect_channels` ne diffèrent que par **ce qu'ils animent** — des rôles de
projecteurs, ou des numéros de canaux. Le reste (forme, période, bornes, durée, fin) est
identique, et c'est un vrai partage : le dupliquer serait neuf champs et un runner en double,
pas une petite redite (cf. l'invariant 6, qui préfère la duplication à la *configuration*, pas à
la factorisation d'un bout commun).
"""

from typing import Awaitable, Callable

NAME_FIELD = {
    "key": "name",
    "label": "Nom",
    "type": "text",
    "default": "effet",
    "hint": (
        "Relancer un effet du même nom remplace l'ancien. « Arrêter l'effet » le vise par ce nom. "
        "Un autre envoi DMX sur un de ses canaux lui en prend la main."
    ),
}

SHAPE_FIELD = {
    "key": "shape",
    "label": "Forme",
    "type": "select",
    "options": ["sine", "triangle", "square", "chase", "random"],
    "option_labels": {
        "sine": "Sinus (respiration)",
        "triangle": "Triangle",
        "square": "Carré (clignotement)",
        "chase": "Chenillard",
        "random": "Aléatoire (scintillement)",
    },
    "default": "sine",
}

ANIMATION_FIELDS = [
    {"key": "lo", "label": "Valeur min (0-255)", "type": "number", "default": 0},
    {"key": "hi", "label": "Valeur max (0-255)", "type": "number", "default": 255},
    {
        "key": "period",
        "label": "Période (s)",
        "type": "number",
        "default": 2,
        "hint": "Durée d'un cycle (pour le chenillard : d'un tour complet).",
    },
    {
        "key": "spread",
        "label": "Décalage entre éléments (%)",
        "type": "number",
        "default": 0,
        "hint": "0 = tous ensemble ; 100 = répartis sur tout le cycle. Sans effet pour Chenillard et Aléatoire.",
    },
    {
        "key": "width",
        "label": "Largeur du chenillard",
        "type": "number",
        "default": 1,
        "hint": "Nombre d'éléments allumés en même temps (Chenillard uniquement).",
    },
    {
        "key": "duration",
        "label": "Durée (s)",
        "type": "number",
        "default": 0,
        "hint": "0 = jusqu'à « Arrêter l'effet ». Dans une séquence : la durée du bloc.",
    },
    {
        "key": "at_end",
        "label": "À la fin",
        "type": "select",
        "options": ["restore", "keep"],
        "option_labels": {"restore": "Revenir à la valeur d'avant", "keep": "Laisser la dernière valeur"},
        "default": "restore",
    },
]


def _number(config: dict, key: str, default: float) -> float:
    try:
        return float(config.get(key) if config.get(key) not in (None, "") else default)
    except (TypeError, ValueError):
        return default


async def start(
    ctx: dict,
    config: dict,
    pl,
    elements: Callable[[dict, object], Awaitable[list[tuple[int, int]]] | list[tuple[int, int]]],
) -> str:
    """Lance l'effet sur les `(device_id, canal)` que le bloc appelant sait désigner."""
    try:
        targets = elements(config, pl)
        await pl.effects.start(
            config.get("name") or "effet",
            targets,
            shape=config.get("shape", "sine"),
            period=_number(config, "period", 2),
            lo=_number(config, "lo", 0),
            hi=_number(config, "hi", 255),
            spread=_number(config, "spread", 0) / 100,
            width=_number(config, "width", 1),
            duration=_number(config, "duration", 0),
            restore=config.get("at_end", "restore") != "keep",
            owner=ctx.get("sequence_id"),
        )
    except ValueError as exc:
        ctx["effect_error"] = str(exc)
        return "error"
    return "success"
