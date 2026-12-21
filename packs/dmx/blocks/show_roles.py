"""Nommer les faders et colorer les pads d'après le projecteur sélectionné.

Des faders figés sur « red, green, blue… » mentent dès qu'on sélectionne un projecteur qui a
d'autres rôles. Ce bloc, posé juste après une sélection, écrit sur chaque fader le rôle qu'il
règle vraiment et donne au pad du dessus la couleur de ce rôle — de quoi se repérer d'un coup
d'œil, à l'écran comme sur le contrôleur.
"""

import extensions
import live

from .. import entities as domain_entities, roles_ui, state as console_state

BLOCK = {
    "kind": "show_roles",
    "label": "Afficher les rôles de la sélection",
    "category": "Sortie",
    "fields": [
        {
            "key": "first_fader",
            "label": "Premier fader (n°)",
            "type": "number",
            "default": 1,
            "hint": "Le numéro affiché sur le fader le plus à gauche. Les 8 suivants suivent.",
        },
        {
            "key": "first_pad",
            "label": "Premier pad (n°)",
            "type": "number",
            "default": 1,
            "hint": "Le pad juste au-dessus de ce fader : il prend la couleur du rôle.",
        },
        {"key": "count", "label": "Combien", "type": "number", "default": 8},
    ],
    "outputs": ["default"],
}


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


async def run(ctx, config, pl):
    selected = sorted(console_state.get_selected_fixture_ids())
    fixtures = domain_entities.fixtures_by_id(pl.session, selected) if selected else []
    # Plusieurs projecteurs sélectionnés : on montre les rôles du premier. Les autres suivront
    # ceux qu'ils partagent, et un fader sans équivalent chez eux ne les touchera pas.
    roles = roles_ui.ordered_roles(fixtures[0]) if fixtures else []

    first_fader = int(config.get("first_fader") or 1)
    first_pad = int(config.get("first_pad") or 1)
    count = max(1, int(config.get("count") or 8))

    # `pl.widget(3)` cherche l'ID GLOBAL d'abord (cf. pl_structure.resolve_widget) : sans la vue,
    # un numéro de pad viserait un widget d'une AUTRE vue. On passe donc toujours la vue courante.
    view_id = ctx.get("view_id")

    for i in range(count):
        role = roles[i] if i < len(roles) else ""
        color = roles_ui.color_of(role) if role else roles_ui.UNKNOWN

        fader = pl.widget(first_fader + i, view=view_id)
        if fader is not None:
            # `widget_command` est le canal prévu pour qu'un flow parle à UN widget sans que le
            # noyau ait à connaître le message : le widget Fader interprète « set_label ».
            await live.broadcast({
                "type": "widget_command", "widget_id": fader.id,
                "command": "set_label", "payload": {"label": role or "—"},
            })

        pad = pl.widget(first_pad + i, view=view_id)
        if pad is not None:
            await live.broadcast({"type": "widget_color", "widget_id": pad.id, "color": color})
            extensions.led_set(pl.session, pad.id, _hex_to_rgb(color))
    return "default"
