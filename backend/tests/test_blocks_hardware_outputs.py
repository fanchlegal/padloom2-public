import socket

from blocks import run_flow
from models import Device
from packs.dmx import transport as dmx
from packs.midi import transport as midi


def _make_graph(node: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, node],
        "edges": [{"id": "e1", "source": "t1", "target": node["id"]}],
    }


async def test_dmx_channels_sends_real_artnet_packet_with_context_value(db_session):
    device = Device(
        name="Univers test",
        kind="dmx_artnet",
        config={"host": "127.0.0.1", "universe": 0},
    )
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        graph = _make_graph(
            {
                "id": "d1",
                "type": "dmx_channels",
                "data": {
                    "device_id": device.id,
                    "channels": [
                        {"channel": 1, "source": "fixed", "value": 200},
                        {"channel": 2, "source": "v"},
                    ],
                },
            }
        )
        log = await run_flow(graph, {"v": 0.5}, db_session)
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert log.steps[0].handle == "success"
    assert packet[18] == 200  # canal 1 fixe
    assert packet[19] == 127 or packet[19] == 128  # canal 2 = round(0.5 * 255)


async def test_dmx_channels_reports_error_on_unknown_device(db_session):
    graph = _make_graph(
        {"id": "d1", "type": "dmx_channels", "data": {"device_id": 999, "channels": []}}
    )
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "error"
    assert "dmx_error" in log.context


async def test_osc_output_sends_real_udp_message_with_context_arg(db_session):
    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", 0))
    recv.settimeout(2)
    port = recv.getsockname()[1]

    device = Device(name="QLab test", kind="osc", config={"host": "127.0.0.1", "port": port})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    try:
        graph = _make_graph(
            {
                "id": "o1",
                "type": "osc_output",
                "data": {"device_id": device.id, "address": "/fader/1", "args": ["$v"]},
            }
        )
        log = await run_flow(graph, {"v": 0.75}, db_session)
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert log.steps[0].handle == "success"
    assert packet.startswith(b"/fader/1\x00\x00\x00\x00")


async def test_midi_output_sends_note_on_with_resolved_velocity(db_session, monkeypatch):
    # Construction du message testée en vrai (mido) ; l'envoi sur un port réel est
    # mocké ici — aucun port MIDI disponible dans cet environnement, cf. DEC-08.
    sent = []
    monkeypatch.setattr(midi, "send", lambda port_name, message: sent.append((port_name, message)))

    device = Device(name="APC test", kind="midi", config={"port_name": "Fake Port"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    graph = _make_graph(
        {
            "id": "m1",
            "type": "midi_output",
            "data": {
                "device_id": device.id,
                "message": "note_on",
                "channel": 0,
                "note": 60,
                "velocity": "$v",
            },
        }
    )
    log = await run_flow(graph, {"v": 1.0}, db_session)

    assert log.steps[0].handle == "success"
    port_name, message = sent[0]
    assert port_name == "Fake Port"
    assert message.note == 60
    assert message.velocity == 127


async def test_midi_output_reports_error_on_unknown_device(db_session):
    graph = _make_graph({"id": "m1", "type": "midi_output", "data": {"device_id": 999}})
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "error"
    assert "midi_error" in log.context
