"""Moteur de séquences : joue une timeline de blocs (cf. .dev/DECISIONS.md DEC-58).

Tous les blocs sont planifiés d'avance au `play()` avec `loop.call_at` sur l'horloge monotone (pas
de `sleep` en chaîne : pas de dérive), comme le moteur de séquences de padloom v1. Chaque bloc est
un bloc de la bibliothèque exécuté par `run_flow` dans sa propre session DB (hors du cycle de
requête, même schéma que `midi_dispatch.py`), donc tout ce qu'un pad peut faire, un bloc de
séquence le peut. Un run par séquence ; jouer une séquence déjà en cours la relance.
"""

import asyncio
import contextvars
import logging
from dataclasses import dataclass, field

from sqlmodel import Session

import extensions
import live
from blocks import run_flow
from db import engine as _default_engine
from packs.sequences.service import resolve_timing, total_duration

_logger = logging.getLogger("sequence_engine")
_engine = _default_engine

PREROLL = 0.02  # laisse le temps à la réponse HTTP / au 1er message WS avant le 1er bloc
TICK_INTERVAL = 0.05
# Blocs dont le champ `fade` vaut par défaut la durée du bloc dans la timeline (une cue lumière
# dure le temps de son fondu, comme dans padloom v1) ; un `fade` explicite dans la config gagne.
_FADE_FROM_DURATION = {"dmx_channels", "dmx_roles", "recall_scene", "audio_set_volume"}
# Blocs d'effet, dont la durée vaut celle du bloc dans la timeline.
_EFFECT_BLOCKS = {"effect_fixtures", "effect_channels"}


def configure(engine=None) -> None:
    """Surcharge l'engine DB (tests, qui utilisent chacun une base isolée)."""
    global _engine
    _engine = engine if engine is not None else _default_engine


@dataclass
class _Run:
    sequence: dict  # id, project_id, name, tracks, blocks (start déjà résolus)
    start_monotonic: float
    total: float
    loop: bool
    handles: list = field(default_factory=list)
    tasks: set = field(default_factory=set)
    running: dict = field(default_factory=dict)  # id du bloc -> sa tâche en cours
    tick: asyncio.Task | None = None
    paused: bool = False
    paused_at: float = 0.0


_runs: dict[int, _Run] = {}
# La tâche du bloc de séquence dans laquelle on s'exécute (héritée par les sous-tâches de `run_flow`,
# où `asyncio.current_task()` n'est PAS la tâche du bloc) — pour qu'un bloc qui arrête sa propre
# séquence (ex. panic) ne s'annule pas lui-même.
_block_task: contextvars.ContextVar[asyncio.Task | None] = contextvars.ContextVar("sequence_block_task", default=None)


def _block_config(block: dict, offset: float) -> dict:
    """Config du bloc à exécuter. `offset` > `start` seulement pour un bloc déjà en cours au moment
    d'un seek : un audio reprend au bon endroit, un fondu ne dure plus que ce qui reste."""
    config = dict(block.get("config", {}))
    elapsed = max(0.0, offset - block["start"])
    if block["type"] in _FADE_FROM_DURATION and config.get("fade") is None:
        config["fade"] = max(0.0, block.get("duration", 0.0) - elapsed)
    if block["type"] == "recall_scene_up_down" and elapsed:
        # Ses deux temps sont toujours dans la config : à la reprise, chacun ne dure que ce qui reste.
        for key in ("fade_up", "fade_down"):
            config[key] = max(0.0, float(config.get(key) or 0) - elapsed)
    if block["type"] in _EFFECT_BLOCKS and not config.get("duration"):
        # Un effet dure le temps de son bloc (durée 0 = jusqu'à un bloc « Arrêter l'effet »).
        config["duration"] = max(0.0, block.get("duration", 0.0) - elapsed)
    if block["type"] == "audio_output" and elapsed:
        config["start_at"] = float(config.get("start_at") or 0) + elapsed
    return config


async def _execute(run: _Run, block: dict, offset: float) -> None:
    _block_task.set(asyncio.current_task())
    sequence = run.sequence
    graph = {
        "nodes": [{"id": "t", "type": "trigger"}, {"id": "b", "type": block["type"], "data": _block_config(block, offset)}],
        "edges": [{"id": "e", "source": "t", "target": "b"}],
    }
    ctx = {
        "trigger_source": "sequence",
        "sequence_id": sequence["id"],
        "block_id": block["id"],
        "project_id": sequence["project_id"],
    }
    await live.broadcast({"type": "sequence_block_fired", "sequence_id": sequence["id"], "block_id": block["id"]})
    try:
        with Session(_engine) as session:
            log = await run_flow(graph, ctx, session)
    except Exception:
        _logger.warning("séquence %s, bloc %s échoué", sequence["id"], block["id"], exc_info=True)
        return
    for step in log.steps:
        if step.error and step.error != "annulé":
            _logger.warning("séquence %s, bloc %s (%s) : %s", sequence["id"], block["id"], block["type"], step.error)


def _fire(run: _Run, block: dict, offset: float = 0.0) -> None:
    if _runs.get(run.sequence["id"]) is not run:
        return  # arrêtée ou relancée entre-temps
    if run.paused:
        return
    task = asyncio.get_running_loop().create_task(_execute(run, block, offset))
    run.tasks.add(task)
    run.running[block["id"]] = task
    task.add_done_callback(run.tasks.discard)
    task.add_done_callback(lambda t, block_id=block["id"]: run.running.pop(block_id, None) if run.running.get(block_id) is t else None)


def _schedule(run: _Run, offset: float) -> None:
    loop = asyncio.get_running_loop()
    muted = {t["id"] for t in run.sequence["tracks"] if t.get("muted")}
    for block in run.sequence["blocks"]:
        if block["track_id"] in muted:
            continue
        start = block["start"]
        if start < offset:
            in_progress = start + block.get("duration", 0.0) > offset
            alive = run.running.get(block["id"])
            # Un bloc déjà en cours (son en pause qu'on reprend) ne doit pas être relancé.
            if in_progress and (alive is None or alive.done()):  # en cours au moment du seek/de la reprise
                run.handles.append(loop.call_soon(_fire, run, block, offset))
            continue
        run.handles.append(loop.call_at(run.start_monotonic + start, _fire, run, block))
    run.handles.append(loop.call_at(max(run.start_monotonic + run.total, loop.time()), _on_end, run))


def _on_end(run: _Run) -> None:
    if _runs.get(run.sequence["id"]) is not run:
        return
    if run.loop and run.total > 0:
        run.start_monotonic += run.total  # pas de dérive cumulée d'un tour à l'autre
        run.handles.clear()
        _schedule(run, 0.0)
        return
    asyncio.get_running_loop().create_task(_finish(run))


async def _finish(run: _Run) -> None:
    # Fin naturelle : les blocs encore en cours (un audio plus long que sa durée déclarée) continuent.
    sequence_id = run.sequence["id"]
    if _runs.get(sequence_id) is run:
        del _runs[sequence_id]
    if run.tick is not None:
        run.tick.cancel()
    await live.broadcast({"type": "sequence_finished", "sequence_id": sequence_id})


def _position(run: _Run) -> float:
    if run.paused:
        return run.paused_at
    return max(0.0, asyncio.get_running_loop().time() - run.start_monotonic)


async def _tick_loop(run: _Run) -> None:
    loop = asyncio.get_running_loop()
    while True:
        await asyncio.sleep(TICK_INTERVAL)
        await live.broadcast(
            {
                "type": "sequence_tick",
                "sequence_id": run.sequence["id"],
                "position": _position(run),
                "total_duration": run.total,
                "paused": run.paused,
            }
        )


async def _cancel_blocks(run: _Run) -> None:
    for handle in run.handles:
        handle.cancel()
    run.handles.clear()
    # Jamais le bloc appelant : un bloc de la séquence (ex. panic) peut lui-même l'arrêter.
    caller = _block_task.get()
    # Arrêt ou déplacement : annoncé sur le bus, pas appelé en direct — un pack n'importe jamais
    # un autre pack (§3.2). `packs/dmx` écoute pour arrêter les effets qu'elle a lancés.
    await extensions.emit_async("sequence_stopped", run.sequence["id"])
    tasks = [t for t in run.tasks if t is not caller and t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def play(sequence: dict, loop: bool = False, from_pos: float = 0.0) -> None:
    """`sequence` : dict de `services.sequences.to_run_dict`. Relance depuis `from_pos` si déjà en cours."""
    if sequence["id"] in _runs:
        await stop(sequence["id"])
    blocks = resolve_timing(sequence["blocks"])
    event_loop = asyncio.get_running_loop()
    run = _Run(
        sequence={**sequence, "blocks": blocks},
        start_monotonic=event_loop.time() - from_pos + PREROLL,
        total=total_duration(blocks),
        loop=loop,
    )
    _runs[sequence["id"]] = run
    _schedule(run, from_pos)
    run.tick = event_loop.create_task(_tick_loop(run))


async def stop(sequence_id: int) -> bool:
    """Arrête la séquence ET les blocs en cours (un audio lancé par elle est coupé). Renvoie False
    si elle ne tournait pas."""
    run = _runs.pop(sequence_id, None)
    if run is None:
        return False
    if run.tick is not None:
        run.tick.cancel()
    await _cancel_blocks(run)
    await live.broadcast({"type": "sequence_finished", "sequence_id": sequence_id})
    return True


async def stop_all() -> None:
    for sequence_id in list(_runs):
        await stop(sequence_id)


async def seek(sequence_id: int, position: float) -> bool:
    run = _runs.get(sequence_id)
    if run is None:
        return False
    await _cancel_blocks(run)  # les sons lancés depuis l'ancienne position sont coupés
    if run.paused:
        run.paused_at = position  # la reprise repartira d'ici
        return True
    run.start_monotonic = asyncio.get_running_loop().time() - position + PREROLL
    _schedule(run, position)
    return True


def _audio_channels(run: _Run) -> set[str]:
    """Canaux des sons de cette séquence qui jouent encore (blocs `audio_output` en cours)."""
    blocks = {b["id"]: b for b in run.sequence["blocks"]}
    return {
        blocks[block_id].get("config", {}).get("channel", "principal")
        for block_id, task in run.running.items()
        if not task.done() and blocks[block_id]["type"] == "audio_output"
    }


async def pause(sequence_id: int) -> bool:
    """Fige la séquence à sa position. Les sons en cours sont mis en pause (au niveau de leur canal :
    tout ce qui joue sur ce canal se fige) ; les autres blocs en cours (un fondu) sont interrompus
    et repartiront de ce qui leur reste à la reprise. Renvoie False si elle ne tourne pas ou l'est déjà."""
    run = _runs.get(sequence_id)
    if run is None or run.paused:
        return False
    run.paused_at = _position(run)
    run.paused = True
    for handle in run.handles:
        handle.cancel()
    run.handles.clear()
    channels = _audio_channels(run)
    blocks = {b["id"]: b for b in run.sequence["blocks"]}
    to_cancel = [t for block_id, t in run.running.items() if blocks[block_id]["type"] != "audio_output"]
    for channel in channels:
        # `packs/audio` écoute pour figer ce qui joue sur ce canal — annoncé, pas appelé en
        # direct (§3.2).
        extensions.emit("sequence_channel_paused", channel)
    for task in to_cancel:
        task.cancel()
    if to_cancel:
        await asyncio.gather(*to_cancel, return_exceptions=True)
    return True


async def resume(sequence_id: int) -> bool:
    run = _runs.get(sequence_id)
    if run is None or not run.paused:
        return False
    run.paused = False
    run.start_monotonic = asyncio.get_running_loop().time() - run.paused_at + PREROLL
    _schedule(run, run.paused_at)
    for channel in _audio_channels(run):
        extensions.emit("sequence_channel_resumed", channel)
    return True


def status(sequence_id: int) -> dict:
    run = _runs.get(sequence_id)
    if run is None:
        return {"running": False, "paused": False, "position": 0.0, "total_duration": 0.0, "loop": False}
    return {
        "running": True,
        "paused": run.paused,
        "position": _position(run),
        "total_duration": run.total,
        "loop": run.loop,
    }
