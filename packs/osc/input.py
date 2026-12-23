"""Entrée OSC (UDP) : un message reçu déclenche le flow des widgets dont le Déclencheur a cette adresse.

L'adresse est réglée dans le bloc Déclencheur (`data.osc_address` du nœud `trigger`, pas de colonne
dédiée — cf. DEC-71). Le serveur écoute un seul port UDP (`OSC_IN_PORT`, 0 = désactivé) ; l'adresse
saisie accepte les jokers `*`, `?`, `[...]`. Comme pour un fader MIDI, un flux rapide de messages
sur une même adresse est réduit à « le dernier gagne » : pendant qu'un flow tourne, seul le message
le plus récent est gardé pour la fois suivante.
"""

import asyncio
import fnmatch
import logging
import os
import time
import traceback

from pythonosc.osc_bundle import OscBundle
from pythonosc.osc_message import OscMessage
from sqlmodel import Session, select

import live
from blocks import run_flow
from models import BlockFlow, Widget

_logger = logging.getLogger(__name__)

OSC_IN_PORT = int(os.environ.get("OSC_IN_PORT", "9000"))
_INDEX_TTL = 2.0  # secondes : un nouveau réglage d'adresse est pris en compte au plus tard après ce délai

_engine = None
_transport: asyncio.DatagramTransport | None = None
_learn_waiter: asyncio.Future | None = None
_index: list[tuple[str, int]] = []  # (adresse saisie, widget_id)
_index_at = 0.0
_busy: set[str] = set()
_pending: dict[str, tuple[str, list]] = {}
_tasks: set[asyncio.Task] = set()
# Dernière valeur reçue par adresse écoutée, qu'une vue ouverte s'en soit servie ou non : donnée au
# flow (`ctx["previous_v"]`), comme pour un fader MIDI.
_positions: dict[str, float] = {}


def _get_engine():
    global _engine
    if _engine is None:
        from db import engine

        _engine = engine
    return _engine


def invalidate() -> None:
    global _index_at
    _index_at = 0.0


def _rebuild_index(session: Session) -> None:
    global _index, _index_at
    entries: list[tuple[str, int]] = []
    for flow in session.exec(select(BlockFlow)).all():
        for node in (flow.graph_data or {}).get("nodes", []):
            address = (node.get("data") or {}).get("osc_address")
            if node.get("type") == "trigger" and isinstance(address, str) and address.startswith("/"):
                entries.append((address, flow.widget_id))
    _index, _index_at = entries, time.monotonic()


def _normalize(args: list) -> float:
    """Premier argument numérique borné à 0..1 (0..1 attendu d'un fader OSC) ; 1.0 s'il n'y en a pas (bouton)."""
    for arg in args:
        if isinstance(arg, bool):
            return 1.0 if arg else 0.0
        if isinstance(arg, (int, float)):
            return max(0.0, min(1.0, float(arg)))
    return 1.0


async def _run(address: str, args: list) -> None:
    with Session(_get_engine()) as session:
        if time.monotonic() - _index_at > _INDEX_TTL:
            _rebuild_index(session)
        wanted = {wid for pattern, wid in _index if fnmatch.fnmatchcase(address, pattern)}
        if not wanted:
            return
        # Même règle que le MIDI (BUG-013) : seules les Vues ouvertes dans un Player comptent, s'il y en a.
        active = live.active_view_ids()
        widgets = [w for w in session.exec(select(Widget).where(Widget.id.in_(wanted))).all()
                   if not active or w.view_id in active]
        value = _normalize(args)
        previous = _positions.get(address)
        _positions[address] = value
        for widget in widgets:
            if widget.block_flow is None:
                continue
            context = {
                "v": value,
                "previous_v": previous,
                "address": address,
                "args": args,
                "widget_id": widget.id,
                "view_id": widget.view_id,
                "project_id": widget.view.project_id if widget.view else None,
                "trigger_source": "osc",
            }
            # Diffusé AVANT le flow, comme le clic et le MIDI : le flash et l'enregistreur de
            # séquence suivent l'appui, pas la fin d'un flow long (fondu, banque audio).
            await live.broadcast({"type": "widget_triggered", "widget_id": widget.id})
            log = await run_flow(widget.block_flow.graph_data, context, session)
            # `shown_v` : un bloc n'a pas suivi le geste et dit où en est resté le widget.
            shown = log.context.get("shown_v", value)
            await live.broadcast({"type": "widget_value", "widget_id": widget.id, "v": shown})


async def _drain(address: str, args: list) -> None:
    try:
        while True:
            try:
                await _run(address, args)
            except Exception:
                _logger.error("Erreur dans le dispatch OSC:\n%s", traceback.format_exc())
            if address not in _pending:
                return
            _, args = _pending.pop(address)
    finally:
        _busy.discard(address)


def handle_message(address: str, args: list) -> None:
    """Point d'entrée d'un message décodé (sur l'event loop)."""
    global _learn_waiter
    if _learn_waiter is not None and not _learn_waiter.done():
        _learn_waiter.set_result({"address": address, "args": args})
        return  # apprentissage en cours : jamais de dispatch normal en parallèle
    if address in _busy:
        _pending[address] = (address, args)
        return
    _busy.add(address)  # avant la création de la tâche : elle ne démarre qu'au prochain tour de boucle
    task = asyncio.get_running_loop().create_task(_drain(address, args))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def _messages(data: bytes):
    """Messages d'un datagramme (message seul ou bundle, éventuellement imbriqué)."""
    if OscBundle.dgram_is_bundle(data):
        for item in OscBundle(data):
            yield from _messages(item.dgram)
    else:
        message = OscMessage(data)
        yield message.address, list(message.params)


class _Protocol(asyncio.DatagramProtocol):
    def datagram_received(self, data: bytes, addr) -> None:
        try:
            for address, args in _messages(data):
                handle_message(address, args)
        except Exception:
            _logger.warning("Datagramme OSC illisible venant de %s", addr)


async def start(engine=None, port: int | None = None) -> None:
    """Ouvre l'écoute UDP. Un port occupé ou interdit n'empêche pas le serveur de démarrer."""
    global _engine, _transport
    if engine is not None:
        _engine = engine
    port = OSC_IN_PORT if port is None else port
    if port == 0 or _transport is not None:
        return
    try:
        _transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            _Protocol, local_addr=("0.0.0.0", port)
        )
    except OSError as exc:
        _logger.error("Entrée OSC désactivée : port UDP %s indisponible (%s)", port, exc)


def stop() -> None:
    global _transport
    if _transport is not None:
        _transport.close()
        _transport = None


def listening_port() -> int | None:
    if _transport is None:
        return None
    return _transport.get_extra_info("sockname")[1]


async def learn(timeout: float = 10.0) -> dict:
    """Prochain message OSC reçu (adresse + arguments) ; `asyncio.TimeoutError` si rien n'arrive."""
    global _learn_waiter
    _learn_waiter = asyncio.get_running_loop().create_future()
    try:
        return await asyncio.wait_for(_learn_waiter, timeout)
    finally:
        _learn_waiter = None
