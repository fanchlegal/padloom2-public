import asyncio
import socket

import pytest
from pythonosc.osc_message_builder import OscMessageBuilder
from sqlmodel import select

import live
from packs.osc import input as osc_input
from models import BlockFlow, Device, View, Widget
from packs.dmx import transport as dmx


def setup_function():
    live._connection_views.clear()
    osc_input._busy.clear()
    osc_input._pending.clear()
    osc_input.invalidate()


def _datagram(address: str, *args) -> bytes:
    builder = OscMessageBuilder(address=address)
    for arg in args:
        builder.add_arg(arg)
    return builder.build().dgram


def _widget(session, address: str, source: str = "fixed", value: int = 200) -> Widget:
    device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    view = View(name="Vue OSC")
    session.add(device)
    session.add(view)
    session.commit()
    widget = Widget(view_id=view.id, kind="pad")
    session.add(widget)
    session.commit()
    session.add(
        BlockFlow(
            widget_id=widget.id,
            graph_data={
                "nodes": [
                    {"id": "t1", "type": "trigger", "data": {"osc_address": address}},
                    {"id": "d1", "type": "dmx_channels", "data": {
                        "device_id": device.id, "channels": [{"channel": 1, "source": source, "value": value}]}},
                ],
                "edges": [{"id": "e1", "source": "t1", "target": "d1"}],
            },
        )
    )
    session.commit()
    return widget


async def _settle() -> None:
    for _ in range(50):
        await asyncio.sleep(0.02)
        if not osc_input._busy and not osc_input._pending:
            return


async def test_osc_message_triggers_flow_with_wildcard_and_value(db_session, monkeypatch):
    monkeypatch.setattr(osc_input, "_engine", db_session.get_bind())
    _widget(db_session, "/pad/*", source="v")
    device_id = db_session.exec(select(Device)).first().id

    for address, args in [("/other", (1.0,)), ("/pad/3", (0.5,))]:
        for msg_address, msg_args in osc_input._messages(_datagram(address, *args)):
            osc_input.handle_message(msg_address, msg_args)
        await _settle()

    assert dmx.get_channels(device_id)[0] == round(0.5 * 255)  # seul /pad/3 a déclenché, avec v=0.5


async def test_osc_announces_the_press_before_running_the_flow(db_session, monkeypatch):
    """L'enregistreur de séquence date l'appui à la réception de `widget_triggered` : un flow
    long (fondu) ne doit pas le retarder."""
    monkeypatch.setattr(osc_input, "_engine", db_session.get_bind())
    _widget(db_session, "/pad/1")
    events: list[str] = []

    async def fake_broadcast(message: dict) -> None:
        events.append(message["type"])

    async def fake_run_flow(*_args, **_kwargs) -> None:
        events.append("flow")

    monkeypatch.setattr(osc_input.live, "broadcast", fake_broadcast)
    monkeypatch.setattr(osc_input, "run_flow", fake_run_flow)
    osc_input.handle_message("/pad/1", [1.0])
    await _settle()

    assert events.index("widget_triggered") < events.index("flow")


async def test_osc_latest_message_wins_while_flow_is_busy(monkeypatch):
    seen = []

    async def fake_run(address, args):
        seen.append(args[0])
        await asyncio.sleep(0.05)

    monkeypatch.setattr(osc_input, "_run", fake_run)
    for value in (1, 2, 3, 4):
        osc_input.handle_message("/fader", [value])
    await _settle()
    await asyncio.sleep(0.15)

    assert seen == [1, 4]  # le premier part, le dernier rattrape, les intermédiaires sont écartés


async def test_osc_learn_returns_next_message_without_dispatching(db_session, monkeypatch):
    monkeypatch.setattr(osc_input, "_engine", db_session.get_bind())
    _widget(db_session, "/learn/me")
    learned = asyncio.ensure_future(osc_input.learn(timeout=2))
    await asyncio.sleep(0.05)
    osc_input.handle_message("/learn/me", [0.25])

    assert await learned == {"address": "/learn/me", "args": [0.25]}
    assert not osc_input._busy  # aucun dispatch normal pendant l'apprentissage


async def test_osc_udp_roundtrip_and_status(db_session, monkeypatch):
    monkeypatch.setattr(osc_input, "_engine", db_session.get_bind())
    await osc_input.start(port=19000)
    try:
        port = osc_input.listening_port()
        assert port == 19000
        learned = asyncio.ensure_future(osc_input.learn(timeout=2))
        await asyncio.sleep(0.05)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.sendto(_datagram("/net/test", 1, "x"), ("127.0.0.1", port))
        sock.close()
        assert await learned == {"address": "/net/test", "args": [1, "x"]}
    finally:
        osc_input.stop()
    assert osc_input.listening_port() is None


def test_osc_normalize():
    assert osc_input._normalize([0.3]) == pytest.approx(0.3)
    assert osc_input._normalize([5]) == 1.0
    assert osc_input._normalize([-2.0]) == 0.0
    assert osc_input._normalize([]) == 1.0
    assert osc_input._normalize(["a", 0.7]) == pytest.approx(0.7)
    assert osc_input._normalize([False]) == 0.0


def test_osc_learn_route_is_409_when_input_disabled(client):
    assert client.get("/api/osc/status").json() == {"port": None}
    assert client.post("/api/osc/learn").status_code == 409
