"""Colorer un pad d'après le contenu d'une mémoire — à l'écran et sur le contrôleur.

Un pad de rappel reste sinon de sa couleur configurée, quoi qu'on enregistre dedans : rien ne
distingue un emplacement vide d'une mémoire pleine, ni une mémoire rouge d'une bleue.
"""

import extensions
import live
from models import Widget


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)

from .. import api as dmx_api, entities as domain_entities

# Couleur d'un emplacement dont on ne peut rien dire : vide, ou enregistré sur un Device où aucun
# projecteur n'est patché. Surtout pas du noir — le pad disparaîtrait de l'écran et s'éteindrait
# sur le contrôleur, alors qu'il reste un emplacement utilisable (BUG-059).
EMPTY_SLOT = "#6b7280"

BLOCK = {
    "kind": "color_from_scene",
    "label": "Couleur d'après une mémoire",
    "category": "Sortie",
    "fields": [
        {
            "key": "scene_id",
            "label": "Mémoire",
            "type": "ref",
            "entity": "scene",
            "default": None,
            "hint": (
                "Prend la couleur que cette mémoire produirait si on la rappelait et la pose sur "
                "le pad (écran + LED). Une mémoire vide garde une couleur d'emplacement. La couleur est "
                "ENREGISTRÉE sur le widget : elle survit au rechargement et le contrôleur la "
                "retrouve en revenant sur la vue."
            ),
        },
        {
            "key": "widget_id",
            "label": "Widget (n° ou libellé)",
            "type": "text",
            "hint": "Vide = le widget dont le flow tourne. Sinon le n° affiché sur le pad (#3) ou son libellé.",
        },
        {
            "key": "brightness",
            "label": "Luminosité (%)",
            "type": "number",
            "default": 100,
            "hint": (
                "Même couleur, plus ou moins vive. Sert à mettre en veilleuse les pads qui ne "
                "sont pas en service, sans leur faire perdre leur couleur."
            ),
        },
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    scene = domain_entities.scene(pl.session, config.get("scene_id"))
    if scene is None:
        ctx["color_from_scene_error"] = f"Mémoire {config.get('scene_id')} introuvable"
        return "error"

    raw = str(config.get("widget_id") or "").strip()
    # La vue est passée explicitement : sans elle, `pl.widget(3)` chercherait l'ID GLOBAL 3 et
    # repeindrait un widget d'une autre vue (cf. pl_structure.resolve_widget).
    ref = int(raw) if raw.isdigit() else raw
    widget_id = pl.widget(ref, view=ctx.get("view_id")).id if raw else ctx.get("widget_id")
    if widget_id is None:
        ctx["color_from_scene_error"] = "Aucun widget à colorer"
        return "error"

    rgb = dmx_api.scene_color(pl.session, scene)
    if not any(rgb):
        rgb = _hex_to_rgb(EMPTY_SLOT)
    # La luminosité s'applique à la couleur RETENUE, emplacement vide compris : une colonne en
    # veilleuse doit s'assombrir en entier, pas seulement là où une mémoire a du contenu.
    brightness = max(0, min(100, int(config.get("brightness") if config.get("brightness") is not None else 100)))
    rgb = tuple(round(c * brightness / 100) for c in rgb)
    color = "#%02x%02x%02x" % rgb

    # Persistée, contrairement à `set_color`/`set_color_led` : la couleur d'un pad de mémoire est
    # une donnée durable (elle dit ce que contient l'emplacement), pas un clignotement. C'est
    # aussi ce qui la fait survivre au changement de vue — le renvoi des LEDs relit `style.color`,
    # et il tourne APRÈS le script d'init d'une vue, donc écraserait une couleur posée en direct.
    widget = pl.session.get(Widget, widget_id)
    if widget is not None:
        widget.style = {**widget.style, "color": color}
        pl.session.add(widget)
        pl.session.commit()

    await live.broadcast({"type": "widget_color", "widget_id": widget_id, "color": color})
    extensions.led_set(pl.session, widget_id, rgb)
    return "success"
