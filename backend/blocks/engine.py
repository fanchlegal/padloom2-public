import asyncio

from sqlmodel import Session

from . import library
from .registry import BLOCK_HANDLERS
from .types import ExecutionLog, ExecutionStep


async def _execute_target(
    node: dict, ctx: dict, nodes: dict, edges: list, log: list, session: Session
) -> None:
    node_type = node.get("type", "")
    node_id = node["id"]
    # Bloc codé en dur d'abord, bloc bibliothèque (fichier .py) en repli — cf. DEC-15.
    handler = BLOCK_HANDLERS.get(node_type) or library.get_handler(node_type)
    if handler is None:
        log.append(ExecutionStep(node_id=node_id, type=node_type, error="type de bloc inconnu"))
        return

    background: list[asyncio.Task] = []

    async def fire_now(handle: str) -> asyncio.Task:
        # Fire-and-forget : un appel manuel depuis le handler (ex. "on_start" d'un
        # bloc audio pendant que le son continue de jouer) ne doit PAS bloquer la
        # suite du handler — sinon un delay chaîné sur cette sortie retarderait la
        # lecture elle-même. La tâche est retournée pour que le handler puisse
        # l'associer à une ressource annulable (ex. un canal audio, cf. DEC-05) ;
        # run_flow l'attend quand même en tâche de fond avant de rendre la main.
        task = asyncio.create_task(_fire(node_id, handle, ctx, nodes, edges, log, session))
        background.append(task)
        return task

    try:
        result = await handler(node.get("data", {}), ctx, session, fire_now)
    except asyncio.CancelledError:
        # Ce nœud a été coupé volontairement depuis l'extérieur (ex. un nouveau
        # son exclusif qui reprend le même canal, cf. outputs/audio.py DEC-05) —
        # le reste du flow continue, ce n'est pas une erreur.
        log.append(ExecutionStep(node_id=node_id, type=node_type, error="annulé"))
        if background:
            await asyncio.gather(*background, return_exceptions=True)
        return
    except Exception as exc:
        # Un bloc fautif (script/appel externe/matériel) ne doit pas interrompre le reste du flow.
        log.append(ExecutionStep(node_id=node_id, type=node_type, error=str(exc)))
        if background:
            await asyncio.gather(*background, return_exceptions=True)
        return
    log.append(ExecutionStep(node_id=node_id, type=node_type, handle=result.handle))
    await _fire(node_id, result.handle, ctx, nodes, edges, log, session)

    if background:
        await asyncio.gather(*background, return_exceptions=True)


async def _fire(
    node_id: str, handle: str, ctx: dict, nodes: dict, edges: list, log: list, session: Session
) -> None:
    targets = [
        nodes[edge["target"]]
        for edge in edges
        if edge["source"] == node_id
        and edge.get("sourceHandle") in (None, handle)
        and edge["target"] in nodes
    ]
    # asyncio.gather (pas une boucle séquentielle) : deux branches issues du même
    # nœud/sortie tournent réellement en parallèle (ex. deux delays de durées
    # différentes ne doivent pas s'additionner, cf. .dev/DECISIONS.md DEC-05).
    await asyncio.gather(*(_execute_target(target, ctx, nodes, edges, log, session) for target in targets))


async def run_flow(
    graph_data: dict, trigger_context: dict, session: Session, entry_name: str | None = None
) -> ExecutionLog:
    nodes = {n["id"]: n for n in graph_data.get("nodes", [])}
    edges = graph_data.get("edges", [])
    ctx = dict(trigger_context)
    log: list[ExecutionStep] = []

    # entry_name=None (défaut) : le déclenchement "normal" (appui Player, API
    # /trigger, MIDI physique) — tous les nœuds `trigger` du flow (cf. BUG-030 :
    # toujours au moins un, jamais un doublon posé par erreur depuis la palette).
    # entry_name donné : uniquement les nœuds `call_entry` dont `data.name`
    # correspond — un flow peut exposer plusieurs "méthodes" nommées, appelables
    # par un AUTRE pad via pl.call(widget_id, name) (cf. blocks/pl.py), sans
    # jamais toucher aux nœuds `trigger` ni à leur invariant de comptage.
    if entry_name is None:
        entry_nodes = [n for n in nodes.values() if n.get("type") == "trigger"]
    else:
        entry_nodes = [
            n for n in nodes.values() if n.get("type") == "call_entry" and n.get("data", {}).get("name") == entry_name
        ]
    await asyncio.gather(*(_fire(n["id"], "default", ctx, nodes, edges, log, session) for n in entry_nodes))

    return ExecutionLog(steps=log, context=ctx)
