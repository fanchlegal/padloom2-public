import asyncio

from blocks import run_flow
from models import Device
from packs.dmx import transport as dmx


def _graph(*nodes: dict) -> dict:
    edges = [{"id": "e0", "source": "t1", "target": nodes[0]["id"]}]
    edges += [{"id": f"e{i + 1}", "source": a["id"], "target": b["id"]} for i, (a, b) in enumerate(zip(nodes, nodes[1:]))]
    return {"nodes": [{"id": "t1", "type": "trigger"}, *nodes], "edges": edges}


def _artnet_device(db_session) -> Device:
    device = Device(name="Panic", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    return device


async def test_panic_blacks_out_and_cancels_pending_delays_and_fades(db_session):
    device = _artnet_device(db_session)
    dmx.set_channels(device.id, {5: 200})
    # Pad A : attend 10 s puis allume le canal 1 — ne doit jamais arriver après le panic.
    late = _graph(
        {"id": "d", "type": "delay", "data": {"seconds": 10}},
        {"id": "o", "type": "dmx_channels", "data": {"device_id": device.id, "channels": [{"channel": 1, "value": 255}]}},
    )
    # Pad B : fondu long vers le canal 2 — doit s'arrêter, pas finir à 255.
    fading = _graph(
        {"id": "f", "type": "dmx_channels", "data": {"device_id": device.id, "channels": [{"channel": 2, "value": 255}], "fade": 10}}
    )
    running = [asyncio.create_task(run_flow(late, {}, db_session)), asyncio.create_task(run_flow(fading, {}, db_session))]
    await asyncio.sleep(0.15)

    log = await run_flow(_graph({"id": "p", "type": "panic"}), {}, db_session)
    await asyncio.wait_for(asyncio.gather(*running), timeout=2)  # les deux flows se terminent (annulés)

    assert log.steps[0].handle == "default"
    assert dmx.get_channels(device.id)[:5] == [0, 0, 0, 0, 0]  # noir, y compris le canal 5 qui était allumé
    await asyncio.sleep(0.2)
    assert dmx.get_channels(device.id)[:2] == [0, 0]  # ni le delay ni le fondu n'ont repris la main


async def test_panic_interrupts_an_audio_fade_out(db_session, monkeypatch):
    from packs.audio import engine as audio
    from tests.test_outputs_audio import _FakePauseablePlayer

    monkeypatch.setattr(audio, "_player", _FakePauseablePlayer())
    audio._channels.clear()
    play = asyncio.create_task(audio.play("a.mp3", channel="principal"))
    await asyncio.sleep(0.01)
    flow = asyncio.create_task(
        run_flow(_graph({"id": "s", "type": "audio_stop", "data": {"channel": "principal", "fade": 10}}), {}, db_session)
    )
    await asyncio.sleep(0.15)

    await run_flow(_graph({"id": "p", "type": "panic"}), {}, db_session)
    log = await asyncio.wait_for(flow, timeout=2)
    await asyncio.gather(play, return_exceptions=True)

    assert audio.status("principal") == "stopped"
    assert log.steps[0].error == "annulé"  # le flow de l'arrêt avec fondu est coupé, pas terminé
