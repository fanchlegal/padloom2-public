"""Montrer sur les faders d'une vue le niveau qu'ils règlent vraiment (général, submasters).

Un fader s'affiche à mi-course tant qu'on ne lui dit rien. Or le niveau vit ici, sur le serveur : on
le lui dit quand sa vue s'ouvre, et quand autre chose que lui le change (valeur fixe, *Panic*, mémoire
donnée à un fader).

ponytail: un fader bougé ne déplace pas un AUTRE fader du même niveau, sur un second écran, avant la
prochaine ouverture ; le dire à chaque image de glissé coûterait une lecture de la base 30 fois par seconde.
"""

from sqlmodel import Session, select

import live
import runtime_state
from blocks import library
from models import BlockFlow, Widget

from . import grand_master, submasters


def _level(kind: str, config: dict) -> float | None:
    """Le niveau que règle ce bloc. `None` : ce n'est pas un bloc de niveau, ou il ne règle rien."""
    if config.get("source", "v") != "v":
        return None
    if kind == "grand_master":
        return grand_master.level()
    if kind == "submaster":
        scene_id = config.get("scene_id")
    elif kind == "submaster_slot":
        scene_id = submasters.assigned(int(config.get("slot") or 1))
    else:
        return None
    return None if scene_id is None else submasters.levels().get(scene_id, 0.0)


def positions(session: Session, view_ids: set[int]) -> dict[int, float]:
    """Widget -> position. Seulement un bloc relié droit au Déclencheur, ou derrière un bloc qui
    annonce rendre la valeur telle quelle (`same_v_output`) : plus loin, un script a pu la changer.
    Un fader qui règle plusieurs niveaux différents n'en montre aucun."""
    if not view_ids:
        return {}
    flows = session.exec(
        select(BlockFlow).join(Widget, BlockFlow.widget_id == Widget.id).where(Widget.view_id.in_(view_ids))
    ).all()
    found: dict[int, float] = {}
    for flow in flows:
        nodes = {n["id"]: n for n in flow.graph_data.get("nodes", [])}
        edges = flow.graph_data.get("edges", [])
        outputs = {(n, None) for n, node in nodes.items() if node.get("type") == "trigger"}
        for edge in edges:
            output = (library.get_meta(nodes.get(edge["target"], {}).get("type", "")) or {}).get("same_v_output")
            if output and (edge["source"], None) in outputs:
                outputs.add((edge["target"], output))
        levels = set()
        for edge in edges:
            source, target = edge["source"], nodes.get(edge["target"])
            if target and ((source, None) in outputs or (source, edge.get("sourceHandle")) in outputs):
                levels.add(_level(target.get("type", ""), target.get("data") or {}))
        levels.discard(None)
        if len(levels) == 1:
            found[flow.widget_id] = levels.pop()
    return found


async def show(session: Session, view_ids: set[int] | None = None) -> None:
    """`view_ids` absent : toutes les vues affichées en ce moment."""
    for widget_id, v in positions(session, live.active_view_ids() if view_ids is None else view_ids).items():
        # Lu par le bloc qui retient un fader physique : c'est ce niveau-là qu'il doit rejoindre.
        runtime_state.set("fader_value", v, "widget", widget_id)
        # `from_block` : ce n'est pas un geste, l'enregistreur de séquences ne doit pas le retenir.
        await live.broadcast({"type": "widget_value", "widget_id": widget_id, "v": v, "from_block": True})
