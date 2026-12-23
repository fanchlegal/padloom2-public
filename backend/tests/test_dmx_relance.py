"""Retrouver la lumière après un redémarrage du serveur (RELANCE-01)."""

import asyncio
import json
import os

import pytest

from blocks.pl import Pl
from factories import make_fixture
from models import Device
from packs.dmx import _panic, effects, grand_master, relance, table
from packs.dmx import transport as dmx
from packs.dmx.api import _fade_owner
from packs.verrou import guard


def _forget():
    """Ce qu'un arrêt net fait perdre : tout ce qui est en mémoire."""
    grand_master.reset()
    table._before.clear()
    _fade_owner.clear()
    dmx._buffers.clear()
    dmx._artnet_targets.clear()
    relance._before.clear()
    relance._written = (None, 0.0)


@pytest.fixture(autouse=True)
def _clean():
    _forget()
    yield
    _forget()


@pytest.fixture
def file(tmp_path):
    return tmp_path / "lumiere.json"


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = 1000.0

        def time(self):
            return self.now

    clock = Clock()
    monkeypatch.setattr(relance, "time", clock)
    return clock


def _device(session, name="A") -> Device:
    device = Device(name=name, kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def _tick(file) -> bool:
    lights = relance._to_write()
    if lights is not None:
        relance._write(file, lights)
    return lights is not None


def _kill_and_restart(file):
    _forget()
    relance.load(file)


def _dates():
    return [light["date"] for light in relance.offered()]


async def test_the_light_comes_back_as_it_was(db_session, file, clock):
    device, other = _device(db_session), _device(db_session, "B")
    db_session.add(make_fixture("Lyre", device.id, 1, {"dimmer": 0, "pan": 1}))
    db_session.commit()
    pl = Pl(db_session, fire=None)
    await pl.dmx.send(device.id, {1: 200, 2: 200, 512: 9})
    await pl.dmx.send(other.id, {7: 70})
    await grand_master.set_level(pl, 0.5)
    outputs = [dmx.get_channels(d.id) for d in (device, other)]
    assert outputs[0][:2] == [100, 200]
    assert _tick(file)

    _kill_and_restart(file)
    assert dmx._buffers == {} and dmx._artnet_targets == {}  # rien n'est parti
    assert relance.offered() == [{"date": 1000.0, "canaux": 4, "general": 0.5}]

    await pl.dmx.send(device.id, {5: 255})  # un geste avant d'avoir répondu
    await relance.put_back(db_session, 1000.0)
    assert [dmx.get_channels(d.id) for d in (device, other)] == outputs  # pas atténué deux fois, 5 éteint
    assert relance.offered() == []
    await grand_master.set_level(pl, 1)
    assert dmx.get_channels(device.id)[0] == 200


async def test_a_gesture_after_a_restart_does_not_erase_what_is_offered(db_session, file, clock):
    pl, device = Pl(db_session, fire=None), _device(db_session)
    await pl.dmx.send(device.id, {1: 200})
    _tick(file)

    clock.now = 2000.0
    _kill_and_restart(file)
    assert not _tick(file)  # rien joué : le fichier ne bouge pas
    _kill_and_restart(file)  # deux redémarrages de suite
    assert _dates() == [1000.0]

    await pl.dmx.send(device.id, {2: 50})
    _tick(file)
    _kill_and_restart(file)
    assert _dates() == [2000.0, 1000.0]  # la plus récente d'abord, l'autre toujours là

    await relance.put_back(db_session, 2000.0)
    assert _dates() == [1000.0]  # s'être trompé de lumière se rattrape
    await relance.put_back(db_session, 2000.0)  # second appui : rien
    await relance.put_back(db_session, 1000.0)
    assert dmx.get_channels(device.id)[:2] == [200, 0]


async def test_discarding_is_remembered(db_session, file, clock):
    await Pl(db_session, fire=None).dmx.send(_device(db_session).id, {1: 200})
    _tick(file)
    _kill_and_restart(file)
    relance.discard()
    assert _tick(file)
    _kill_and_restart(file)
    assert relance.offered() == []


async def test_a_blackout_offers_nothing(db_session, file, clock):
    device = _device(db_session)
    await Pl(db_session, fire=None).dmx.send(device.id, {1: 200})
    _tick(file)
    await _panic(db_session)
    _tick(file)
    _kill_and_restart(file)
    assert relance.offered() == []


async def test_only_the_last_lights_are_kept(db_session, file, clock):
    pl, device = Pl(db_session, fire=None), _device(db_session)
    for evening in range(8):
        clock.now = 1000.0 + evening
        await pl.dmx.send(device.id, {1: 10 + evening})
        _tick(file)
        _kill_and_restart(file)
    assert _dates() == [1007.0, 1006.0, 1005.0, 1004.0, 1003.0]


async def test_a_moving_channel_is_kept_where_it_is_going(db_session, file, clock):
    pl, device = Pl(db_session, fire=None), _device(db_session)
    await pl.dmx.send(device.id, {2: 40})
    await effects.start("e", [(device.id, 2)], bind=db_session.get_bind(), shape="sine", hi=255)
    fade = asyncio.create_task(pl.dmx.send(device.id, {1: 200}, fade=0.3))
    await asyncio.sleep(0.1)
    assert _tick(file)
    await asyncio.sleep(0.1)
    assert not _tick(file)  # ni un fondu ni un effet ne fait réécrire à chaque image
    await fade
    await effects.stop_all()
    _kill_and_restart(file)
    await relance.put_back(db_session, 1000.0)
    assert dmx.get_channels(device.id)[:2] == [200, 40]


async def test_putting_back_takes_over_a_running_fade_and_shows_on_screens(db_session, file, clock, monkeypatch):
    pl, device = Pl(db_session, fire=None), _device(db_session)
    await pl.dmx.send(device.id, {1: 200})
    _tick(file)
    _kill_and_restart(file)
    fade = asyncio.create_task(pl.dmx.send(device.id, {1: 10, 3: 10}, fade=5))
    await asyncio.sleep(0.05)
    seen = []

    async def broadcast(message):
        seen.append(message)

    monkeypatch.setattr("live.broadcast", broadcast)
    await relance.put_back(db_session, 1000.0)
    with pytest.raises(asyncio.CancelledError):
        await fade
    assert dmx.get_channels(device.id)[:3] == [200, 0, 0]
    assert seen[0]["type"] == "dmx_state" and seen[0]["channels"][1] == 200


async def test_the_date_follows_a_light_that_does_not_move(db_session, file, clock):
    await Pl(db_session, fire=None).dmx.send(_device(db_session).id, {1: 200})
    assert _tick(file)
    clock.now += 30
    assert not _tick(file)
    clock.now += 31
    assert _tick(file)
    clock.now -= 500  # heure de l'ordinateur reculée
    assert _tick(file)
    _kill_and_restart(file)
    assert _dates() == [561.0]


async def test_a_missing_or_failing_device_does_not_deprive_the_others(db_session, file, clock, monkeypatch):
    pl = Pl(db_session, fire=None)
    gone, usb, ok = _device(db_session, "Parti"), _device(db_session, "Boîtier"), _device(db_session, "Nœud")
    for device in (gone, usb, ok):
        await pl.dmx.send(device.id, {1: 200})
    _tick(file)
    _kill_and_restart(file)
    db_session.delete(gone)
    usb.kind = "dmx_usb"  # sans port : l'envoi échoue, comme un boîtier débranché
    db_session.commit()

    with pytest.raises(ValueError, match="Boîtier.*reste proposée"):
        await relance.put_back(db_session, 1000.0)
    assert dmx.get_channels(ok.id)[0] == 200
    assert _dates() == [1000.0]

    db_session.delete(usb)
    db_session.delete(ok)
    db_session.commit()
    with pytest.raises(ValueError, match="n'existent plus"):
        await relance.put_back(db_session, 1000.0)


@pytest.mark.parametrize(
    "content",
    [b"", b'[{"date": 1, "gener', b"\xff\xfe", b"{}", b"null",
     b'[{"date":1,"general":1,"univers":{"1":{"900":3}}}]', b'[{"date":1,"general":7,"univers":{"1":{"1":3}}}]'],
)
def test_a_damaged_file_offers_nothing_and_is_replaced(file, content):
    file.write_bytes(content)
    relance.load(file)
    assert relance.offered() == []
    grand_master.apply(1, {1: 5})
    assert _tick(file)
    relance.load(file)
    assert len(relance.offered()) == 1


async def test_a_write_cut_short_keeps_the_previous_light(db_session, file, clock, monkeypatch):
    pl, device = Pl(db_session, fire=None), _device(db_session)
    await pl.dmx.send(device.id, {1: 200})
    _tick(file)
    await pl.dmx.send(device.id, {1: 10})

    def cut(fd):
        raise OSError("disque plein")

    monkeypatch.setattr(os, "fsync", cut)
    with pytest.raises(OSError):
        _tick(file)
    _kill_and_restart(file)
    await relance.put_back(db_session, 1000.0)
    assert dmx.get_channels(device.id)[0] == 200


async def test_a_script_sending_nonsense_does_not_stop_the_notes(file):
    grand_master.apply(1, {1: "n'importe quoi", 2: 80, 0: 3, 600: 3, 4: 999, "5": 7})
    assert relance._asked() == {1: {2: 80, 4: 255}}


async def test_the_loop_writes_alone_retries_and_a_normal_stop_loses_nothing(file, monkeypatch):
    monkeypatch.setattr(relance, "EVERY", 0.01)
    monkeypatch.setattr(relance, "_file", lambda: file)
    real, calls = relance._write, []

    def flaky(path, lights):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("disque plein")
        real(path, lights)

    monkeypatch.setattr(relance, "_write", flaky)
    relance.start()
    try:
        grand_master.apply(1, {1: 5})
        async with asyncio.timeout(5):
            while not file.exists():
                await asyncio.sleep(0.01)
        grand_master.apply(1, {1: 6})  # la toute dernière valeur avant l'arrêt
    finally:
        relance.stop()
    assert json.loads(file.read_bytes())[0]["univers"] == {"1": {"1": 6}}


def test_from_the_page_while_the_show_is_locked(client):
    body = {"name": "Univers", "kind": "dmx_artnet", "config": {"host": "127.0.0.1", "universe": 0}}
    device_id = client.post("/api/devices", json=body).json()["id"]
    relance._before[:] = [
        relance.Light(date=date, general=1, univers={device_id: {1: int(date)}}) for date in (20.5, 10.25)
    ]
    guard.set_locked(True)
    try:
        with client.websocket_connect(f"/ws/dmx/table/{device_id}") as ws:

            def after(n):
                while (message := ws.receive_json())["recu"] != n:
                    pass
                return message

            assert [light["date"] for light in ws.receive_json()["avant"]] == [20.5, 10.25]
            ws.send_json({"n": 1, "remettre": 20.5})
            state = after(1)
            assert (state["sortie"][0], state["erreur"], len(state["avant"])) == (20, "", 1)
            ws.send_json({"n": 2, "ecarter": True})
            state = after(2)
            assert (state["sortie"][0], state["avant"]) == (20, [])
    finally:
        guard.set_locked(False)
