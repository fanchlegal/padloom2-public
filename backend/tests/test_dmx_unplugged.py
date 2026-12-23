"""Un boîtier DMX USB débranché ne prive pas les autres périphériques (BUG-120)."""

import asyncio

import pytest

from blocks.pl import Pl
from factories import make_scene
from models import Device
from packs.dmx import effects, grand_master, submasters
from packs.dmx import transport as dmx


@pytest.fixture(autouse=True)
def _clean():
    def reset():
        submasters.reset()
        grand_master.reset()
        dmx._buffers.clear()
        dmx._last_usb_sent.clear()  # sinon l'envoi suivant est remis à plus tard, et n'échoue pas

    reset()
    yield
    reset()


@pytest.fixture
def devices(db_session):
    """Le boîtier d'abord : c'est son erreur qui privait les suivants."""
    box = Device(name="Boîtier", kind="dmx_usb", config={"port": "/dev/absent"})
    net = Device(name="Nœud", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    for device in (box, net):
        db_session.add(device)
        db_session.commit()
    return box.id, net.id


def _scene(db_session, devices, value):
    scene = make_scene("M", [{"device_id": d, "channel": 1, "value": value} for d in devices])
    db_session.add(scene)
    db_session.commit()
    return scene.id


async def test_submaster(db_session, devices):
    scene_id = _scene(db_session, devices, 200)
    with pytest.raises(OSError):  # le bloc doit encore pouvoir le dire
        await submasters.set_level(Pl(db_session, fire=None), scene_id, 0.5)
    assert dmx.get_channels(devices[1])[0] == 100


async def test_a_fader_still_changes_scene(db_session, devices):
    pl = Pl(db_session, fire=None)
    first, second = _scene(db_session, devices, 200), _scene(db_session, devices, 50)
    await submasters.assign(pl, 1, first)
    with pytest.raises(OSError):
        await submasters.set_level(pl, first, 1)
    dmx._last_usb_sent.clear()
    await submasters.assign(pl, 1, second)
    assert submasters.assigned(1) == second
    assert dmx.get_channels(devices[1])[0] == 0  # l'ancienne est redescendue là où c'est possible


async def test_effect_goes_on_and_comes_back_when_plugged_again(db_session, devices, monkeypatch):
    box, net = devices
    await Pl(db_session, fire=None).dmx.send(net, {1: 40})
    monkeypatch.setattr(effects, "RETRY", 0.2)
    plugged, tries, received = False, [], []

    def send_usb(port, device_id, values, baudrate):
        tries.append(values)
        if not plugged:
            raise OSError("débranché")
        received.append(values)

    monkeypatch.setattr(dmx, "send_usb", send_usb)
    bind = db_session.get_bind()
    await effects.start("e", [(box, 1), (net, 1)], bind=bind, shape="sine", period=0.4, lo=100, hi=250)
    seen = set()
    for _ in range(25):
        await asyncio.sleep(0.02)
        seen.add(dmx.get_channels(net)[0])
    assert len(seen) > 4  # l'Art-Net bouge toujours
    assert 1 < len(tries) <= 4  # réessayé, mais pas à chaque image
    plugged = True
    await asyncio.sleep(0.35)
    assert len(received) > 1

    plugged = False
    await effects.stop_all()
    assert dmx.get_channels(net)[0] == 40  # la valeur d'avant est rendue, boîtier débranché ou non
