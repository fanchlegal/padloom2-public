import runtime_state
from packs.dmx import state as console_state
import live
from blocks import run_flow


def setup_function():
    runtime_state._widget_toggle_state.clear()


def _make_graph(node: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, node],
        "edges": [{"id": "e1", "source": "t1", "target": node["id"]}],
    }


async def test_toggle_state_flips_and_branches_on_each_call(db_session):
    graph = _make_graph({"id": "x1", "type": "toggle_state", "data": {"key": "power"}})

    first = await run_flow(graph, {"widget_id": 7}, db_session)
    second = await run_flow(graph, {"widget_id": 7}, db_session)

    assert first.steps[0].handle == "on"
    assert second.steps[0].handle == "off"


async def test_toggle_state_without_widget_id_defaults_to_off(db_session):
    # Cas défensif : un flow déclenché hors contexte widget (ex. futur usage
    # sans widget_id dans ctx) ne doit pas planter, juste rester "off".
    graph = _make_graph({"id": "x1", "type": "toggle_state", "data": {}})
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "off"


async def test_set_color_broadcasts_widget_color(db_session, monkeypatch):
    broadcasts: list[dict] = []

    async def fake_broadcast(message: dict) -> None:
        broadcasts.append(message)

    monkeypatch.setattr(live, "broadcast", fake_broadcast)

    graph = _make_graph({"id": "c1", "type": "set_color", "data": {"color": "#ff0000"}})
    log = await run_flow(graph, {"widget_id": 9}, db_session)

    assert log.steps[0].handle == "default"
    assert broadcasts == [{"type": "widget_color", "widget_id": 9, "color": "#ff0000"}]


async def test_route_by_trigger_source_branches_on_known_origins(db_session):
    graph = _make_graph({"id": "r1", "type": "route_by_trigger_source"})

    http_log = await run_flow(graph, {"trigger_source": "http"}, db_session)
    midi_log = await run_flow(graph, {"trigger_source": "midi"}, db_session)

    assert http_log.steps[0].handle == "http"
    assert midi_log.steps[0].handle == "midi"
    assert (await run_flow(graph, {"trigger_source": "schedule"}, db_session)).steps[0].handle == "schedule"


async def test_route_by_trigger_source_falls_back_to_autre_for_unknown_or_missing_origin(db_session):
    graph = _make_graph({"id": "r1", "type": "route_by_trigger_source"})

    unknown_log = await run_flow(graph, {"trigger_source": "dmx"}, db_session)
    missing_log = await run_flow(graph, {}, db_session)
    osc_log = await run_flow(graph, {"trigger_source": "osc"}, db_session)

    assert unknown_log.steps[0].handle == "autre"
    assert missing_log.steps[0].handle == "autre"
    assert osc_log.steps[0].handle == "osc"


async def test_set_color_does_nothing_without_widget_id_or_color(db_session, monkeypatch):
    broadcasts: list[dict] = []

    async def fake_broadcast(message: dict) -> None:
        broadcasts.append(message)

    monkeypatch.setattr(live, "broadcast", fake_broadcast)

    graph = _make_graph({"id": "c1", "type": "set_color", "data": {}})
    await run_flow(graph, {"widget_id": 9}, db_session)

    assert broadcasts == []


async def test_widget_command_broadcasts_command_and_payload(db_session, monkeypatch):
    broadcasts: list[dict] = []

    async def fake_broadcast(message: dict) -> None:
        broadcasts.append(message)

    monkeypatch.setattr(live, "broadcast", fake_broadcast)

    graph = _make_graph(
        {
            "id": "w1",
            "type": "widget_command",
            "data": {"command": "set_remaining", "payload": {"seconds": 90}},
        }
    )
    log = await run_flow(graph, {"widget_id": 12}, db_session)

    assert log.steps[0].handle == "default"
    assert broadcasts == [
        {"type": "widget_command", "widget_id": 12, "command": "set_remaining", "payload": {"seconds": 90}}
    ]


async def test_widget_command_does_nothing_without_widget_id_or_command(db_session, monkeypatch):
    broadcasts: list[dict] = []

    async def fake_broadcast(message: dict) -> None:
        broadcasts.append(message)

    monkeypatch.setattr(live, "broadcast", fake_broadcast)

    graph = _make_graph({"id": "w1", "type": "widget_command", "data": {"payload": {"seconds": 90}}})
    await run_flow(graph, {"widget_id": 12}, db_session)

    assert broadcasts == []


async def test_next_step_advances_loops_and_resets(db_session):
    def graph(**data):
        return _make_graph({"id": "n1", "type": "next_step", "data": {"name": "show", "count": 3, **data}})

    reset_graph = _make_graph({"id": "r1", "type": "reset_step", "data": {"name": "show"}})

    async def go(**data):
        return (await run_flow(graph(**data), {"widget_id": 1}, db_session)).steps[0].handle

    runtime_state._step_counters.clear()
    assert [await go() for _ in range(5)] == ["1", "2", "3", "1", "2"]
    await run_flow(reset_graph, {"widget_id": 1}, db_session)
    assert await go() == "1"
    runtime_state._step_counters.clear()
    assert [await go(loop="stay") for _ in range(5)] == ["1", "2", "3", "3", "3"]


async def test_set_color_led_lights_screen_and_physical_pad(monkeypatch):
    import extensions
    import live
    from packs.base.blocks import set_color_led

    leds, sent = [], []

    async def fake_broadcast(message):
        sent.append(message)

    monkeypatch.setattr(extensions, "_led_sink", lambda session, widget_id, rgb: leds.append((widget_id, rgb)))
    monkeypatch.setattr(live, "broadcast", fake_broadcast)

    class FakePl:
        session = object()

    out = await set_color_led.run({"widget_id": 7}, {"color": "#ff8000"}, FakePl())

    assert out == "default"
    assert sent == [{"type": "widget_color", "widget_id": 7, "color": "#ff8000"}]
    assert leds == [(7, (255, 128, 0))]
