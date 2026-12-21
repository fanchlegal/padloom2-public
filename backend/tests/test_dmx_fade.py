import asyncio
import time

from blocks.pl import Pl
from models import Device
from packs.dmx import transport as dmx


def _make_pl(db_session) -> Pl:
    return Pl(db_session, fire=None)


def _artnet_device(db_session) -> Device:
    device = Device(name="Fondu", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    return device


async def test_fade_ramps_up_and_ends_exactly_on_target(db_session):
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)
    seen: list[int] = []

    task = asyncio.create_task(pl.dmx.send(device.id, {1: 200}, fade=0.5))
    started = time.monotonic()
    while not task.done():
        seen.append(dmx.get_channels(device.id)[0])
        await asyncio.sleep(0.02)
    elapsed = time.monotonic() - started

    assert dmx.get_channels(device.id)[0] == 200
    assert seen == sorted(seen) and 0 < len(set(seen)) > 3  # montée progressive, pas un saut
    assert 0.45 <= elapsed <= 0.8


async def test_new_send_takes_over_a_running_fade(db_session):
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    slow = asyncio.create_task(pl.dmx.send(device.id, {1: 255}, fade=1.0))
    await asyncio.sleep(0.2)
    await pl.dmx.send(device.id, {1: 10})  # instantané, reprend le canal
    await asyncio.gather(slow, return_exceptions=True)

    assert slow.cancelled()  # le fondu interrompu n'émet pas de "success" (flow annulé, comme un delay coupé)
    assert dmx.get_channels(device.id)[0] == 10  # et n'a pas repris la main


async def test_fade_on_unknown_device_raises_immediately(db_session):
    pl = _make_pl(db_session)
    try:
        await pl.dmx.send(999, {1: 255}, fade=5.0)
    except ValueError:
        return
    raise AssertionError("ValueError attendue")
