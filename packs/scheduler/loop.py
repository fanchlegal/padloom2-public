"""Planificateur : réveille chaque seconde les flows dont le Déclencheur porte un horaire.

Le réglage vit dans les données du nœud `trigger` (comme l'adresse OSC) :
`schedule_every` (secondes), `schedule_at` ("HH:MM", heure locale du serveur) et
`schedule_days` (0 = lundi … 6 = dimanche, vide = tous les jours). Une échéance manquée parce que
le serveur était arrêté, ou parce qu'un tour a pris du retard, est sautée — jamais rattrapée.
Contrairement au MIDI et à l'OSC, la vue n'a pas besoin d'être ouverte dans un Player.
"""

import asyncio
import logging
import time
import traceback
from datetime import datetime
from typing import NamedTuple

from sqlmodel import Session, select

import live
from blocks import run_flow
from models import BlockFlow, Widget

_logger = logging.getLogger(__name__)

_TICK = 1.0  # secondes : précision du planificateur
_INDEX_TTL = 5.0  # un nouvel horaire est pris en compte au plus tard après ce délai

_engine = None
_task: asyncio.Task | None = None
_index: list["Schedule"] = []
_index_at = 0.0
_state: dict[tuple, object] = {}  # prochaine échéance (every) ou dernière minute jouée (at)
_busy: set[int] = set()  # widgets dont le flow tourne encore : pas de chevauchement
_runs: set[asyncio.Task] = set()


class Schedule(NamedTuple):
    widget_id: int
    node_id: str
    every: float | None
    at: str | None
    days: tuple[int, ...]


def _get_engine():
    global _engine
    if _engine is None:
        from db import engine

        _engine = engine
    return _engine


def invalidate() -> None:
    global _index_at
    _index_at = 0.0


def parse(widget_id: int, node: dict) -> Schedule | None:
    """Lit les réglages d'un nœud `trigger` ; une valeur illisible est ignorée, pas fatale."""
    data = node.get("data") or {}
    every = data.get("schedule_every")
    every = float(every) if isinstance(every, (int, float)) and not isinstance(every, bool) and every >= 1 else None
    at = data.get("schedule_at")
    try:
        at = datetime.strptime(at, "%H:%M").strftime("%H:%M")
    except (TypeError, ValueError):
        at = None
    days = data.get("schedule_days")
    days = tuple(sorted({d for d in days if isinstance(d, int) and 0 <= d <= 6})) if isinstance(days, list) else ()
    if every is None and at is None:
        return None
    return Schedule(widget_id, str(node.get("id")), every, at, days)


def due(entries: list[Schedule], now: float, moment: datetime, state: dict) -> list[Schedule]:
    """Les entrées à jouer maintenant. `now` est monotone (intervalles), `moment` est l'heure locale."""
    fired: list[Schedule] = []
    seen: set[tuple] = set()
    for e in entries:
        if e.every:
            key = (e.widget_id, e.node_id, "every", e.every)
            seen.add(key)
            if now >= state.setdefault(key, now + e.every):
                state[key] = now + e.every  # sauter les tours perdus, ne pas les rattraper
                fired.append(e)
        if e.at:
            key = (e.widget_id, e.node_id, "at", e.at, e.days)
            seen.add(key)
            minute = moment.strftime("%Y-%m-%d %H:%M")
            if moment.strftime("%H:%M") == e.at and (not e.days or moment.weekday() in e.days) and state.get(key) != minute:
                state[key] = minute
                fired.append(e)
    for key in [k for k in state if k not in seen]:
        del state[key]
    return fired


async def _run(widget_id: int) -> None:
    try:
        with Session(_get_engine()) as session:
            widget = session.get(Widget, widget_id)
            if widget is None or widget.block_flow is None:
                return
            context = {
                "v": 1.0,
                "widget_id": widget.id,
                "view_id": widget.view_id,
                "project_id": widget.view.project_id if widget.view else None,
                "trigger_source": "schedule",
            }
            await run_flow(widget.block_flow.graph_data, context, session)
            await live.broadcast({"type": "widget_triggered", "widget_id": widget.id})
    except Exception:
        _logger.error("Erreur dans le flow planifié du widget %s:\n%s", widget_id, traceback.format_exc())
    finally:
        _busy.discard(widget_id)


async def _tick() -> None:
    global _index, _index_at
    if time.monotonic() - _index_at > _INDEX_TTL:
        with Session(_get_engine()) as session:
            entries = []
            for flow in session.exec(select(BlockFlow)).all():
                for node in (flow.graph_data or {}).get("nodes", []):
                    entry = parse(flow.widget_id, node) if node.get("type") == "trigger" else None
                    if entry:
                        entries.append(entry)
        _index, _index_at = entries, time.monotonic()
    for entry in due(_index, time.monotonic(), datetime.now(), _state):
        if entry.widget_id in _busy:
            continue
        _busy.add(entry.widget_id)
        task = asyncio.get_running_loop().create_task(_run(entry.widget_id))
        _runs.add(task)
        task.add_done_callback(_runs.discard)


async def _loop() -> None:
    while True:
        try:
            await _tick()
        except Exception:
            _logger.error("Erreur du planificateur:\n%s", traceback.format_exc())
        await asyncio.sleep(_TICK)


def start() -> None:
    global _task
    if _task is None:
        _task = asyncio.get_running_loop().create_task(_loop())


def stop() -> None:
    global _task
    for task in [_task, *_runs]:
        if task is not None:
            task.cancel()
    _task = None
