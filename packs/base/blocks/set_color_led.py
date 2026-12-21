import extensions
import live

# Ce bloc allume DEUX choses avec la même couleur :
#   1. le pad affiché dans le Player   -> un message WebSocket `widget_color` (comme « Couleur du widget »)
#   2. le bouton physique du contrôleur -> `extensions.led_set`, le « puits » du noyau
#
# Le puits est ce qui permet à ce pack de ne rien savoir du MIDI : il passe (widget, rgb) au noyau,
# le pack midi (enregistré comme puits) retrouve le déclencheur « midi » du widget, son port et
# l'encodage propre au matériel (APC, Launchpad…), et envoie le SysEx/note qu'il faut.
# Sans déclencheur midi sur le widget, ou sans matériel branché : rien ne se passe côté physique,
# et ce n'est pas une erreur.

BLOCK = {
    "kind": "set_color_led",
    "label": "Couleur du pad + LED physique",
    "category": "Sortie",
    "fields": [
        {
            "key": "color",
            "label": "Couleur",
            "type": "color",
            "default": "#ff0000",
            "hint": "Allume le pad à l'écran ET le bouton physique lié (déclencheur MIDI du widget). "
            "Non persistée : le widget reprend sa couleur configurée au rechargement.",
        },
        {
            "key": "widget_id",
            "label": "Widget (n° ou libellé)",
            "type": "text",
            "hint": "Vide = le widget dont le flow tourne. Sinon le n° affiché sur le pad (#3) ou son libellé, dans la même vue.",
        },
    ],
    "outputs": ["default"],
}


def _hex_to_rgb(color: str) -> tuple[int, int, int] | None:
    color = color.lstrip("#")
    if len(color) != 6:
        return None
    try:
        return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    except ValueError:
        return None


async def run(ctx, config, pl):
    raw = str(config.get("widget_id") or "").strip()  # champ texte : "3", pas 3
    # Le numéro affiché sur le pad (#3) est le local_no, propre à la vue — pas l'id en base. D'où
    # la vue passée explicitement : `pl.widget(3)` seul chercherait d'abord l'ID GLOBAL 3 et
    # allumerait un widget d'une autre vue (cf. pl_structure.resolve_widget, BUG-060).
    ref = int(raw) if raw.isdigit() else raw
    widget_id = pl.widget(ref, view=ctx.get("view_id")).id if raw else ctx.get("widget_id")
    color = config.get("color")
    rgb = _hex_to_rgb(color) if color else None
    if widget_id is None or rgb is None:
        return "default"

    await live.broadcast({"type": "widget_color", "widget_id": widget_id, "color": color})  # 1. écran
    extensions.led_set(pl.session, widget_id, rgb)  # 2. bouton physique
    return "default"
