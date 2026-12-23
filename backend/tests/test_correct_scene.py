"""Le bloc « Corriger une mémoire » (COMPLETER-01) : seuls les canaux retouchés changent."""

import asyncio

import pytest
from blocks import run_flow
from blocks.pl import Pl
from factories import make_fixture, make_scene
from models import Device

from packs.dmx import _panic, effects, grand_master, state, submasters, table
from packs.dmx import entities as domain_entities
from packs.dmx import transport as dmx
from packs.dmx.api import _fade_owner


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)  # rien ne sort sur le réseau

    def reset():
        grand_master.reset()
        submasters.reset()
        table._before.clear()
        _fade_owner.clear()
        state.leave_blind(apply=False)
        state._touched.clear()
        state._recalled.clear()
        state._programmer_values.clear()
        dmx._buffers.clear()

    reset()
    yield
    reset()


class Show:
    """Un univers, quatre gradateurs (canaux 1 à 4), et des mémoires écrites en `{canal: valeur}`."""

    def __init__(self, session) -> None:
        self.session = session
        self.device = self._add(Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})).id
        self.fixtures = {n: self._add(make_fixture(f"P{n}", self.device, n, {"dimmer": 0})).id for n in range(1, 5)}

    def _add(self, row):
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    def scene(self, name: str, levels: dict[int, int]) -> int:
        return self._add(make_scene(name, [{"device_id": self.device, "channel": c, "value": v} for c, v in levels.items()])).id

    def levels(self, scene_id: int) -> dict[int, int]:
        return {e["channel"]: e["value"] for e in domain_entities.scene(self.session, scene_id).entries}

    def out(self, *channels: int) -> list[int]:
        return [dmx.get_channels(self.device)[c - 1] for c in channels]

    async def run(self, kind: str, **data):
        graph = {"nodes": [{"id": "t", "type": "trigger"}, {"id": "n", "type": kind, "data": data}],
                 "edges": [{"id": "e", "source": "t", "target": "n"}]}
        log = await run_flow(graph, {}, self.session)
        return log.steps[0].handle, log.context

    async def recall(self, scene_id: int, fade: float = 0):
        return await self.run("recall_scene", scene_id=scene_id, fade=fade)

    async def retouch(self, channel: int, value: int, fade: float = 0):
        return await self.run("dmx_roles", fixture_ids=[self.fixtures[channel]], fade=fade,
                              roles=[{"role": "dimmer", "source": "fixed", "value": value}])

    async def correct(self, scene_id):
        handle, ctx = await self.run("correct_scene", scene_id=scene_id)
        assert ("correct_scene_error" in ctx) == (handle == "error")
        return handle


@pytest.fixture
def show(db_session):
    return Show(db_session)


async def test_only_the_retouched_channel_changes(show):
    scene = show.scene("Nuit", {1: 10, 2: 20, 3: 30})
    await show.recall(scene)
    await show.retouch(2, 200)

    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 10, 2: 200, 3: 30}
    assert domain_entities.scene(show.session, scene).name == "Nuit"
    assert show.out(1, 2, 3) == [10, 200, 30]  # la lumière, elle, ne bouge pas

    await show.recall(show.scene("Noir", {1: 0, 2: 0, 3: 0}))
    await show.recall(scene)
    assert show.out(1, 2, 3) == [10, 200, 30]
    assert await show.correct(scene) == "error"  # une retouche ne sert qu'une fois


async def test_a_projector_the_memory_did_not_have_is_added(show):
    scene = show.scene("Nuit", {1: 10})
    await show.recall(scene)
    await show.retouch(4, 90)
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 10, 4: 90}


async def test_same_channel_number_on_another_device_is_another_channel(show):
    scene = show.scene("Nuit", {1: 10})
    other = show._add(Device(name="V", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 1})).id
    fixture = show._add(make_fixture("Q", other, 1, {"dimmer": 0})).id
    await show.run("dmx_roles", fixture_ids=[fixture], roles=[{"role": "dimmer", "source": "fixed", "value": 77}])
    assert await show.correct(scene) == "success"
    assert domain_entities.scene(show.session, scene).entries == [
        {"device_id": show.device, "channel": 1, "value": 10}, {"device_id": other, "channel": 1, "value": 77}]


async def test_nothing_retouched_or_no_memory_changes_nothing(show):
    scene = show.scene("Nuit", {1: 10})
    await show.recall(scene)
    assert await show.correct(scene) == "error"
    assert show.levels(scene) == {1: 10}

    await show.retouch(1, 200)
    assert await show.correct(9999) == "error"
    assert await show.correct(None) == "error"
    assert await show.correct(show.fixtures[1]) == "error"  # un projecteur n'est pas une mémoire
    assert await show.correct(scene) == "success"  # la retouche attendait toujours


async def test_an_abandoned_retouch_does_not_enter_the_memory(show):
    # Le piège du geste : on retouche, on se ravise en rappelant la mémoire, on retouche autre chose.
    scene = show.scene("Nuit", {1: 10, 2: 20, 3: 30})
    await show.recall(scene)
    await show.retouch(1, 255)
    await show.recall(scene)
    await show.retouch(2, 200)
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 10, 2: 200, 3: 30}


async def test_panic_abandons_the_retouches(show):
    scene = show.scene("Nuit", {1: 10})
    await show.retouch(1, 200)
    await _panic(show.session)
    assert await show.correct(scene) == "error"
    assert show.levels(scene) == {1: 10}


async def test_the_grand_master_is_not_recorded(show):
    scene = show.scene("Nuit", {1: 10, 2: 20})
    await show.recall(scene)
    await show.retouch(2, 200)
    await grand_master.set_level(Pl(show.session, fire=None), 0.5)
    assert show.out(2) == [100]
    assert await show.correct(scene) == "success"
    await show.recall(scene)
    await show.retouch(1, 80)  # retouché général déjà baissé
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 80, 2: 200}


async def test_during_a_recall_fade_only_the_retouch_is_taken(show):
    scene = show.scene("Nuit", {1: 200, 2: 200})
    fading = asyncio.create_task(show.recall(scene, fade=0.4))
    await asyncio.sleep(0.12)
    await show.retouch(2, 50)
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 200, 2: 50}
    await fading
    assert show.out(1, 2) == [200, 50]


async def test_a_retouch_still_fading_is_recorded_at_its_target(show):
    scene = show.scene("Nuit", {1: 10})
    fading = asyncio.create_task(show.retouch(1, 200, fade=0.3))
    await asyncio.sleep(0.1)
    assert show.out(1)[0] < 200
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 200}
    await fading


async def test_an_effect_on_a_retouched_channel_does_not_hide_the_retouch(show):
    scene = show.scene("Nuit", {1: 10, 2: 20})
    await show.retouch(1, 200)
    await effects.start("e", [(show.device, 1), (show.device, 2)], bind=show.session.get_bind(), shape="hold", hi=99)
    try:
        await asyncio.sleep(0.08)
        assert show.out(1, 2) == [99, 99]
        assert await show.correct(scene) == "success"
        assert show.levels(scene) == {1: 200, 2: 20}
    finally:
        await effects.stop("e")


async def test_an_effect_that_keeps_its_values_replaces_the_retouch(show):
    scene = show.scene("Nuit", {1: 10})
    await show.retouch(1, 200)
    await effects.start("e", [(show.device, 1)], bind=show.session.get_bind(), shape="hold", hi=99, restore=False)
    await asyncio.sleep(0.08)
    await effects.stop("e", restore=False)
    assert await show.correct(scene) == "error"


async def test_light_table_trials_never_enter_the_memory(show):
    scene = show.scene("Nuit", {1: 10, 2: 20})
    await table.move(show.session, show.device, {1: 255})
    assert await show.correct(scene) == "error"

    await show.retouch(2, 200)
    await table.move(show.session, show.device, {2: 33})  # essai par-dessus une retouche
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 10, 2: 200}


async def test_blind_correction_changes_the_memory_not_the_light(show):
    scene = show.scene("Nuit", {1: 10, 2: 20})
    await show.run("blind_enter")
    await show.recall(scene)
    assert await show.correct(scene) == "error"  # rappelée, pas retouchée
    await show.retouch(2, 200)
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 10, 2: 200}
    assert show.out(1, 2) == [0, 0]

    await show.run("blind_discard")
    assert show.levels(scene) == {1: 10, 2: 200}  # annuler l'aveugle ne défait pas la correction
    assert await show.correct(scene) == "error"


async def test_blind_recall_of_another_memory_does_not_leak_into_the_corrected_one(show):
    first, second = show.scene("Nuit", {1: 10, 3: 30}), show.scene("Jour", {2: 20})
    await show.run("blind_enter")
    await show.recall(first)
    await show.retouch(3, 99)
    await show.recall(first)  # retouche abandonnée
    await show.recall(second)
    await show.retouch(2, 200)
    assert await show.correct(second) == "success"
    assert show.levels(second) == {2: 200}


async def test_after_applying_the_blind_the_recalled_channels_are_still_not_retouches(show):
    first, second = show.scene("Nuit", {1: 10}), show.scene("Jour", {2: 20})
    await show.run("blind_enter")
    await show.recall(first)
    await show.run("blind_apply")
    await show.retouch(2, 200)
    assert await show.correct(second) == "success"
    assert show.levels(second) == {2: 200}


async def test_discarding_the_blind_gives_back_an_earlier_retouch(show):
    scene = show.scene("Nuit", {1: 10})
    await show.retouch(1, 200)
    await show.run("blind_enter")
    await show.recall(scene)
    await show.run("blind_discard")
    assert await show.correct(scene) == "success"
    assert show.levels(scene) == {1: 200}


async def test_the_other_block_still_replaces_everything(show):
    scene = show.scene("Nuit", {1: 10, 2: 20})
    await show.recall(scene)
    await show.retouch(2, 200)
    await show.run("record_into_scene", scene_id=scene)
    assert show.levels(scene) == {2: 200}
