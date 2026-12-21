import asyncio
from datetime import datetime

from packs.scheduler import loop
from models import BlockFlow, Device, View, Widget
from packs.dmx import transport as dmx


def _node(**data):
    return {"id": "t1", "type": "trigger", "data": data}


def test_parse_ignores_garbage_and_normalizes():
    assert loop.parse(1, _node()) is None
    assert loop.parse(1, _node(schedule_every=0.5, schedule_at="25:00")) is None
    entry = loop.parse(1, _node(schedule_every=30, schedule_at="7:05", schedule_days=[6, 0, 9, "x"]))
    assert entry == loop.Schedule(1, "t1", 30.0, "07:05", (0, 6))


def test_due_every_skips_missed_turns():
    state, entry = {}, [loop.Schedule(1, "t1", 10.0, None, ())]
    moment = datetime(2026, 9, 28, 12, 0)  # un lundi
    assert loop.due(entry, 100.0, moment, state) == []  # première vue : l'échéance est dans 10 s
    assert loop.due(entry, 110.0, moment, state) == entry
    assert loop.due(entry, 111.0, moment, state) == []
    assert loop.due(entry, 500.0, moment, state) == entry  # en retard : un seul tour, pas trente
    assert loop.due(entry, 501.0, moment, state) == []


def test_due_at_fires_once_per_matching_minute_and_day():
    state, entry = {}, [loop.Schedule(1, "t1", None, "18:30", (0,))]
    monday = datetime(2026, 9, 28, 18, 30, 5)
    assert loop.due(entry, 0, monday, state) == entry
    assert loop.due(entry, 1, monday.replace(second=40), state) == []  # même minute
    assert loop.due(entry, 2, datetime(2026, 9, 29, 18, 30), state) == []  # mardi
    assert loop.due(entry, 3, datetime(2026, 10, 5, 18, 30), state) == entry  # lundi suivant
    assert loop.due([], 4, monday, state) == [] and state == {}  # entrée retirée : état purgé


async def test_tick_runs_the_flow_with_schedule_source(db_session, monkeypatch):
    monkeypatch.setattr(loop, "_engine", db_session.get_bind())
    device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    view = View(name="Vue planifiée")
    db_session.add(device)
    db_session.add(view)
    db_session.commit()
    widget = Widget(view_id=view.id, kind="pad")
    db_session.add(widget)
    db_session.commit()
    db_session.add(BlockFlow(widget_id=widget.id, graph_data={
        "nodes": [
            {"id": "t1", "type": "trigger", "data": {"schedule_every": 1}},
            {"id": "d1", "type": "dmx_channels", "data": {
                "device_id": device.id, "channels": [{"channel": 1, "source": "fixed", "value": 77}]}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "d1"}],
    }))
    db_session.commit()
    loop._state.clear()
    loop._busy.clear()
    loop.invalidate()

    now = [1000.0]
    monkeypatch.setattr(loop.time, "monotonic", lambda: now[0])
    await loop._tick()  # indexe : la première échéance est dans 1 s
    now[0] += 1.5
    await loop._tick()
    await asyncio.gather(*loop._runs)

    assert dmx.get_channels(device.id)[0] == 77
