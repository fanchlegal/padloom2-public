"""Éclairer une rangée de pads d'après les projecteurs sélectionnés.

Posé juste après « Sélection projecteurs », ce bloc rallume toute la rangée : pleine couleur pour
les pads dont le projecteur est sélectionné, veilleuse pour les autres.

Il **relit la sélection** au lieu de supposer qu'un seul pad est en service, donc il reste juste
quand plusieurs projecteurs sont sélectionnés en même temps (mode « toggle » ou « add ») — ce
qu'une suite de blocs « Couleur du pad » ne sait pas faire.

Il n'a pas besoin qu'on lui dise quel pad sélectionne quoi : il lit les blocs posés derrière
chaque pad de la rangée. Un pad qui ne sélectionne rien n'est pas touché.
"""

import extensions
import live
from errors import NotFoundError

from .. import state as console_state

BLOCK = {
    "kind": "show_selection",
    "label": "Éclairer les pads de sélection",
    "category": "Sortie",
    "fields": [
        {
            "key": "first_pad",
            "label": "Premier pad (n°)",
            "type": "number",
            "default": 1,
            "hint": "Le numéro affiché sur le pad de sélection le plus à gauche. Les suivants suivent.",
        },
        {"key": "count", "label": "Combien", "type": "number", "default": 8},
        {
            "key": "dim",
            "label": "Veilleuse (%)",
            "type": "number",
            "default": 50,
            "hint": "Luminosité des pads non sélectionnés. En dessous de 25 %, la LED du "
            "contrôleur s'éteint complètement — le pad reste visible à l'écran.",
        },
    ],
    "outputs": ["default"],
}


def _hex_to_rgb(color: str) -> tuple[int, int, int] | None:
    color = str(color or "").lstrip("#")
    if len(color) != 6:
        return None
    try:
        return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    except ValueError:
        return None


def _dim(color: str, percent: int) -> str:
    """La même couleur, moins lumineuse. Chaque pad garde ainsi son identité : le passer en gris
    ferait perdre l'information de quel projecteur c'est."""
    rgb = _hex_to_rgb(color)
    if rgb is None:
        return color
    return "#%02x%02x%02x" % tuple(round(c * percent / 100) for c in rgb)


def _fixtures_of(flow: dict) -> set[int]:
    """Les projecteurs que ce pad sélectionne, lus dans son propre flux de blocs. Vide s'il n'en
    sélectionne aucun — ce n'est alors pas un pad de sélection, et on le laisse tranquille."""
    ids: set[int] = set()
    for node in flow.get("nodes") or []:
        if node.get("type") != "select_fixture":
            continue
        for raw in (node.get("data") or {}).get("fixture_ids") or []:
            try:
                ids.add(int(raw))
            except (TypeError, ValueError):
                continue
    return ids


async def run(ctx, config, pl):
    selected = console_state.get_selected_fixture_ids()
    first = int(config.get("first_pad") or 1)
    count = max(1, int(config.get("count") or 8))
    dim = min(100, max(0, int(config.get("dim") if config.get("dim") is not None else 50)))
    # Le numéro affiché sur un pad est propre à sa vue : sans la vue, `pl.widget(3)` irait
    # chercher le widget d'id 3, peut-être dans une autre vue.
    view_id = ctx.get("view_id")

    for number in range(first, first + count):
        try:
            pad = pl.widget(number, view=view_id)
        except NotFoundError:
            continue  # la rangée est plus courte que prévu : rien à éclairer
        fixtures = _fixtures_of(pad.flow)
        if not fixtures:
            continue
        # Allumé quand TOUS ses projecteurs sont sélectionnés : un pad de groupe (« FACE ») ne
        # s'allume donc que si le groupe entier est en service, ce qui est l'information utile.
        color = str(pad.style.get("color") or "#ffffff")
        shown = color if fixtures <= selected else _dim(color, dim)
        rgb = _hex_to_rgb(shown)
        if rgb is None:
            continue
        await live.broadcast({"type": "widget_color", "widget_id": pad.id, "color": shown})
        extensions.led_set(pl.session, pad.id, rgb)
    return "default"
