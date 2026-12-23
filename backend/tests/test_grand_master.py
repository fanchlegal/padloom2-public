"""Le niveau général de la sortie DMX (GRANDMASTER-01) — le 9e fader d'un APC mini."""

import asyncio

import pytest

from blocks.pl import Pl
from factories import make_fixture
from models import Device
from packs.dmx import grand_master
from packs.dmx import transport as dmx


@pytest.fixture(autouse=True)
def _full_level():
    grand_master.reset()
    yield
    grand_master.reset()


def _make_pl(db_session) -> Pl:
    return Pl(db_session, fire=None)


def _artnet_device(db_session, name="Général") -> Device:
    device = Device(name=name, kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    return device


async def test_level_scales_what_goes_out(db_session):
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {1: 200})
    assert dmx.get_channels(device.id)[0] == 200

    await grand_master.set_level(pl, 0.5)
    assert dmx.get_channels(device.id)[0] == 100


async def test_lowering_then_raising_gives_the_light_back(db_session):
    # Le point dur : à 0 la sortie ne contient plus aucune information. Sans le souvenir de ce qui
    # a été demandé, remonter le fader ne rendrait rien du tout.
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {1: 180, 2: 90})
    await grand_master.set_level(pl, 0.0)
    assert dmx.get_channels(device.id)[:2] == [0, 0]

    await grand_master.set_level(pl, 1.0)
    assert dmx.get_channels(device.id)[:2] == [180, 90]


async def test_non_intensity_channels_are_left_alone(db_session):
    # Une lyre ne doit pas partir en butée quand on baisse le général : seuls les canaux
    # d'intensité sont mis à l'échelle (même règle que les submasters).
    device = _artnet_device(db_session)
    db_session.add(make_fixture("Lyre", device.id, 10, {"dimmer": 0, "pan": 1}))
    db_session.commit()
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {10: 200, 11: 200})
    await grand_master.set_level(pl, 0.5)

    assert dmx.get_channels(device.id)[9] == 100  # dimmer : baissé
    assert dmx.get_channels(device.id)[10] == 200  # pan : intact


async def test_a_send_made_while_lowered_is_scaled_too(db_session):
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    await grand_master.set_level(pl, 0.5)
    await pl.dmx.send(device.id, {1: 100})

    assert dmx.get_channels(device.id)[0] == 50
    await grand_master.set_level(pl, 1.0)
    assert dmx.get_channels(device.id)[0] == 100  # ce qui avait été demandé, pas 50


async def test_a_fade_does_not_start_from_an_already_scaled_value(db_session):
    # Général à 50 %, canal demandé à 200 (donc 100 en sortie) : un fondu vers 200 ne doit pas
    # repartir de 100 — sans quoi il monterait en visant une cible qu'il a déjà atteinte.
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {1: 200})
    await grand_master.set_level(pl, 0.5)

    seen: list[int] = []
    task = asyncio.create_task(pl.dmx.send(device.id, {1: 200}, fade=0.3))
    while not task.done():
        seen.append(dmx.get_channels(device.id)[0])
        await asyncio.sleep(0.02)
    await task

    assert dmx.get_channels(device.id)[0] == 100  # 200 demandés, général à 50 %
    assert set(seen) == {100}  # plat : on fond de 200 vers 200, pas de 100 vers 200


async def test_panic_puts_the_general_back_to_full(db_session):
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {1: 200})
    await grand_master.set_level(pl, 0.2)
    await pl.panic()

    assert grand_master.level() == 1.0
    assert dmx.get_channels(device.id)[0] == 0  # le panic noircit, il ne rend pas la lumière


async def test_block_reads_the_widget_value(db_session):
    from packs.dmx.blocks import grand_master as block

    device = _artnet_device(db_session)
    pl = _make_pl(db_session)
    await pl.dmx.send(device.id, {1: 200})

    await block.run({"v": 0.25}, {"source": "v"}, pl)
    assert dmx.get_channels(device.id)[0] == 50

    await block.run({}, {"source": "fixed", "level": 100}, pl)
    assert dmx.get_channels(device.id)[0] == 200


async def test_a_channel_claimed_by_two_fixtures_is_scaled_when_either_calls_it_intensity(db_session):
    # BUG-056 : patch où l'on branche l'un OU l'autre à la même adresse. Le laser voit le canal 1
    # comme « mode », le projecteur de lumière comme « red ». Exclure dès qu'un seul dit
    # non-intensité gelait tout le projecteur de lumière : le général n'avait aucun effet.
    device = _artnet_device(db_session)
    db_session.add(make_fixture("Laser", device.id, 1, {"mode": 0, "pan": 4}))
    db_session.add(make_fixture("PC LED", device.id, 1, {"red": 0, "amber": 4}))
    db_session.commit()
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {1: 200, 5: 200})
    await grand_master.set_level(pl, 0.5)

    assert dmx.get_channels(device.id)[0] == 100  # canal 1 : « red » gagne sur « mode »
    assert dmx.get_channels(device.id)[4] == 100  # canal 5 : « amber » gagne sur « pan »


async def test_a_channel_only_ever_non_intensity_is_still_left_alone(db_session):
    # L'inverse doit rester vrai, sinon une lyre partirait en butée quand on baisse le général.
    device = _artnet_device(db_session)
    db_session.add(make_fixture("Lyre", device.id, 20, {"dimmer": 0, "pan": 1}))
    db_session.commit()
    pl = _make_pl(db_session)

    await pl.dmx.send(device.id, {20: 200, 21: 200})
    await grand_master.set_level(pl, 0.5)

    assert dmx.get_channels(device.id)[19] == 100  # dimmer : baissé
    assert dmx.get_channels(device.id)[20] == 200  # pan : intact


async def test_an_unplugged_box_does_not_stop_the_others(db_session):
    # BUG-119 : le boîtier passe en premier, et son erreur arrêtait la boucle.
    box = Device(name="Boîtier", kind="dmx_usb", config={"port": "/dev/absent"})
    db_session.add(box)
    db_session.commit()
    device = _artnet_device(db_session)
    pl = _make_pl(db_session)
    grand_master.apply(box.id, {1: 200})
    await pl.dmx.send(device.id, {1: 200})

    with pytest.raises(OSError):  # le bloc doit encore pouvoir le dire
        await grand_master.set_level(pl, 0)
    assert dmx.get_channels(device.id)[0] == 0
