from packs.dmx import entities as domain_entities
import socket

from packs.dmx import state as console_state
from blocks import run_flow
from models import Device, Entity, View
from factories import make_fixture, make_scene
from packs.dmx import transport as dmx


def setup_function():
    console_state._selected_fixture_ids.clear()
    console_state._programmer_values.clear()
    console_state._touched.clear()


def _make_graph(node: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, node],
        "edges": [{"id": "e1", "source": "t1", "target": node["id"]}],
    }


def _make_device_and_two_fixtures(session) -> tuple[Device, Entity, Entity]:
    device = Device(name="Univers test", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    session.add(device)
    session.commit()
    session.refresh(device)

    f1 = make_fixture(name="Proj 1", device_id=device.id, base_channel=1, roles={"red": 0, "green": 1, "blue": 2})
    f2 = make_fixture(name="Proj 2", device_id=device.id, base_channel=4, roles={"red": 0, "green": 1, "blue": 2})
    session.add(f1)
    session.add(f2)
    session.commit()
    session.refresh(f1)
    session.refresh(f2)
    return device, f1, f2


async def test_select_fixture_updates_selection(db_session):
    graph = _make_graph(
        {"id": "s1", "type": "select_fixture", "data": {"fixture_ids": [1, 2], "mode": "replace"}}
    )
    log = await run_flow(graph, {}, db_session)

    assert log.context["selected_fixture_ids"] == [1, 2]
    assert console_state.get_selected_fixture_ids() == {1, 2}


async def test_dmx_roles_sends_real_packet_and_touches_programmer(db_session):
    device, f1, f2 = _make_device_and_two_fixtures(db_session)
    console_state.select_fixtures([f1.id, f2.id], mode="replace")

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        graph = _make_graph(
            {
                "id": "d1",
                "type": "dmx_roles",
                "data": {"roles": [{"role": "red", "source": "fixed", "value": 200}]},
            }
        )
        log = await run_flow(graph, {}, db_session)
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert log.steps[0].handle == "success"
    assert packet[18] == 200  # Proj 1 : base_channel=1, offset "red"=0 -> canal 1
    assert packet[21] == 200  # Proj 2 : base_channel=4, offset "red"=0 -> canal 4

    touched = {(e["device_id"], e["channel"], e["value"]) for e in console_state.touched_entries()}
    assert touched == {(device.id, 1, 200), (device.id, 4, 200)}


async def test_dmx_roles_errors_when_no_fixture_has_the_role(db_session):
    device = Device(name="Univers test", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    fixture = make_fixture(name="Dimmer seul", device_id=device.id, base_channel=1, roles={"dimmer": 0})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)

    console_state.select_fixtures([fixture.id], mode="replace")

    graph = _make_graph(
        {"id": "d1", "type": "dmx_roles", "data": {"roles": [{"role": "red", "value": 100}]}}
    )
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert console_state.touched_entries() == []


async def test_dmx_roles_errors_without_selection(db_session):
    graph = _make_graph(
        {"id": "d1", "type": "dmx_roles", "data": {"roles": [{"role": "red", "value": 100}]}}
    )
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "dmx_error" in log.context


async def test_record_scene_captures_only_touched_channels(db_session):
    console_state.set_programmer_value(device_id=1, channel=1, value=200)
    console_state.set_programmer_value(device_id=1, channel=2, value=50)

    graph = _make_graph({"id": "r1", "type": "record_scene", "data": {"name": "Ma scène"}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "success"
    scene = domain_entities.scene(db_session, log.context["recorded_scene_id"])
    assert scene.name == "Ma scène"
    assert sorted(scene.entries, key=lambda e: e["channel"]) == [
        {"device_id": 1, "channel": 1, "value": 200},
        {"device_id": 1, "channel": 2, "value": 50},
    ]
    assert console_state.touched_entries() == []


async def test_record_scene_errors_when_nothing_touched(db_session):
    graph = _make_graph({"id": "r1", "type": "record_scene", "data": {}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "record_scene_error" in log.context


async def test_recall_scene_sends_real_packet_for_stored_entries(db_session):
    device = Device(name="Univers test", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    scene = make_scene(name="Bleu nuit", entries=[{"device_id": device.id, "channel": 3, "value": 180}])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        graph = _make_graph({"id": "rc1", "type": "recall_scene", "data": {"scene_id": scene.id}})
        log = await run_flow(graph, {}, db_session)
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert log.steps[0].handle == "success"
    assert packet[20] == 180  # canal 3


async def test_recall_scene_reports_error_on_unknown_scene(db_session):
    graph = _make_graph({"id": "rc1", "type": "recall_scene", "data": {"scene_id": 999}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "recall_scene_error" in log.context


async def test_switch_view_sets_active_view_id_in_context(db_session):
    view = View(name="Enregistrement")
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)

    graph = _make_graph({"id": "sv1", "type": "switch_view", "data": {"target_view_id": view.id}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "success"
    assert log.context["active_view_id"] == view.id


async def test_switch_view_reports_error_on_unknown_view(db_session):
    graph = _make_graph({"id": "sv1", "type": "switch_view", "data": {"target_view_id": 999}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "switch_view_error" in log.context


async def test_dmx_roles_uses_own_fixtures_without_console_selection(db_session):
    device, f1, f2 = _make_device_and_two_fixtures(db_session)
    graph = _make_graph(
        {"id": "d1", "type": "dmx_roles", "data": {"fixture_ids": [f2.id], "roles": [{"role": "red", "value": 90}]}}
    )
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "success"
    assert {(e["device_id"], e["channel"], e["value"]) for e in console_state.touched_entries()} == {(device.id, 4, 90)}


async def test_dmx_roles_sets_several_roles_and_errors_when_none_matches(db_session):
    device, f1, f2 = _make_device_and_two_fixtures(db_session)
    node = {"id": "d1", "type": "dmx_roles", "data": {"fixture_ids": [f1.id],
            "roles": [{"role": "red", "value": 10}, {"role": "green", "value": 20}]}}
    log = await run_flow(_make_graph(node), {}, db_session)
    assert log.steps[0].handle == "success"
    assert {(e["channel"], e["value"]) for e in console_state.touched_entries()} == {(1, 10), (2, 20)}

    node["data"]["roles"] = [{"role": "strobe", "value": 1}]
    log = await run_flow(_make_graph(node), {}, db_session)
    assert log.steps[0].handle == "error"
    assert "strobe" in log.context["dmx_error"]




# ── Enregistrer DANS une mémoire existante (record_into_scene) ───────────────


async def test_record_into_scene_overwrites_the_memory_and_keeps_its_name(db_session):
    # Le point de toute la brique : la mémoire garde son id, donc le pad qui la rappelle
    # continue de la rappeler — c'est ce qui boucle « enregistrer → rappeler » sans l'ordinateur.
    scene = make_scene(name="Emplacement 1", entries=[{"device_id": 1, "channel": 9, "value": 11}])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)
    scene_id = scene.id

    console_state.set_programmer_value(device_id=1, channel=1, value=200)
    console_state.set_programmer_value(device_id=1, channel=2, value=50)

    graph = _make_graph({"id": "r1", "type": "record_into_scene", "data": {"scene_id": scene_id}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "success"
    assert log.context["recorded_scene_id"] == scene_id  # la MÊME mémoire, pas une de plus
    stored = domain_entities.scene(db_session, scene_id)
    assert stored.name == "Emplacement 1"
    assert sorted(stored.entries, key=lambda e: e["channel"]) == [
        {"device_id": 1, "channel": 1, "value": 200},
        {"device_id": 1, "channel": 2, "value": 50},
    ]  # l'ancien canal 9 a disparu : on écrase, on ne fusionne pas
    assert console_state.touched_entries() == []


async def test_record_into_scene_errors_when_nothing_touched(db_session):
    scene = make_scene(name="Emplacement 2", entries=[])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    graph = _make_graph({"id": "r1", "type": "record_into_scene", "data": {"scene_id": scene.id}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert "record_into_scene_error" in log.context


async def test_record_into_scene_errors_on_a_deleted_memory(db_session):
    console_state.set_programmer_value(device_id=1, channel=1, value=200)

    graph = _make_graph({"id": "r1", "type": "record_into_scene", "data": {"scene_id": 9999}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "error"
    assert console_state.touched_entries() != []  # rien n'est perdu : les canaux restent marqués


async def test_clear_touched_forgets_the_markers_without_changing_the_light(db_session):
    console_state.set_programmer_value(device_id=1, channel=1, value=200)
    assert console_state.touched_entries() != []

    graph = _make_graph({"id": "c1", "type": "clear_touched", "data": {}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "default"
    assert console_state.touched_entries() == []
    # Un enregistrement qui suit ne reprend donc pas le réglage abandonné.
    graph = _make_graph({"id": "r1", "type": "record_scene", "data": {}})
    assert (await run_flow(graph, {}, db_session)).steps[0].handle == "error"


# ── Couleur d'un pad d'après le contenu d'une mémoire ────────────────────────


async def test_scene_color_reads_the_stored_values_not_the_live_channels(db_session):
    from packs.dmx.api import scene_color

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    db_session.add(make_fixture("PC", device.id, 1, {"red": 0, "green": 1, "blue": 2}))
    db_session.commit()

    scene = make_scene(name="Bleu", entries=[
        {"device_id": device.id, "channel": 1, "value": 0},
        {"device_id": device.id, "channel": 2, "value": 0},
        {"device_id": device.id, "channel": 3, "value": 200},
    ])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    assert scene_color(db_session, domain_entities.scene(db_session, scene.id)) == (0, 0, 200)


async def test_scene_color_of_an_empty_memory_is_black(db_session):
    from packs.dmx.api import scene_color

    scene = make_scene(name="Vide", entries=[])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    assert scene_color(db_session, domain_entities.scene(db_session, scene.id)) == (0, 0, 0)


async def test_color_from_scene_errors_on_a_deleted_memory(db_session):
    graph = _make_graph({"id": "c1", "type": "color_from_scene", "data": {"scene_id": 9999}})
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "error"


async def test_color_from_scene_persists_the_colour_on_the_widget(db_session):
    # Persistée, sinon la couleur disparaîtrait au rechargement ET serait écrasée par le renvoi
    # des LEDs au changement de vue, qui relit `style.color`.
    from models import BlockFlow, View, Widget

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    db_session.add(make_fixture("PC", device.id, 1, {"red": 0, "green": 1, "blue": 2}))
    scene = make_scene(name="Vert", entries=[{"device_id": device.id, "channel": 2, "value": 180}])
    view = View(name="V")
    db_session.add_all([scene, view])
    db_session.commit()
    db_session.refresh(scene)
    db_session.refresh(view)
    widget = Widget(view_id=view.id, kind="pad", style={"color": "#6b7280", "label": "slot"})
    db_session.add(widget)
    db_session.commit()
    db_session.refresh(widget)

    graph = {
        "nodes": [{"id": "t", "type": "trigger"},
                  {"id": "c", "type": "color_from_scene", "data": {"scene_id": scene.id}}],
        "edges": [{"id": "e", "source": "t", "target": "c"}],
    }
    db_session.add(BlockFlow(widget_id=widget.id, graph_data=graph))
    db_session.commit()

    log = await run_flow(graph, {"widget_id": widget.id}, db_session)
    assert log.steps[0].handle == "success"
    db_session.refresh(widget)
    assert widget.style["color"] == "#00b400"  # le vert enregistré, pas le gris d'avant
    assert widget.style["label"] == "slot"  # le reste du style est conservé


# ── Donner une mémoire à un fader (assignation de submaster) ─────────────────


def _two_scenes(db_session, device_id):
    a = make_scene(name="A", entries=[{"device_id": device_id, "channel": 1, "value": 200}])
    b = make_scene(name="B", entries=[{"device_id": device_id, "channel": 2, "value": 100}])
    db_session.add_all([a, b])
    db_session.commit()
    db_session.refresh(a)
    db_session.refresh(b)
    return a, b


async def test_a_fader_plays_whichever_memory_was_given_to_it(db_session):
    from packs.dmx import submasters, transport as dmx

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    dmx._buffers.pop(device.id, None)
    submasters.reset()
    a, b = _two_scenes(db_session, device.id)

    graph = _make_graph({"id": "a1", "type": "assign_scene", "data": {"scene_id": a.id, "slot": 3}})
    assert (await run_flow(graph, {}, db_session)).steps[0].handle == "success"
    graph = _make_graph({"id": "s1", "type": "submaster_slot", "data": {"slot": 3, "source": "v"}})
    await run_flow(graph, {"v": 0.5}, db_session)
    assert dmx.get_channels(device.id)[0] == 100  # la mémoire A, à moitié

    # On donne l'autre mémoire au MÊME fader : A redescend, sinon elle resterait mélangée en HTP
    # alors que plus aucun fader ne la tient.
    graph = _make_graph({"id": "a2", "type": "assign_scene", "data": {"scene_id": b.id, "slot": 3}})
    await run_flow(graph, {}, db_session)
    assert dmx.get_channels(device.id)[0] == 0

    graph = _make_graph({"id": "s2", "type": "submaster_slot", "data": {"slot": 3, "source": "v"}})
    await run_flow(graph, {"v": 1.0}, db_session)
    assert dmx.get_channels(device.id)[1] == 100  # la mémoire B, à fond


async def test_a_fader_without_a_memory_says_so_instead_of_doing_nothing(db_session):
    from packs.dmx import submasters

    submasters.reset()
    graph = _make_graph({"id": "s1", "type": "submaster_slot", "data": {"slot": 7, "source": "v"}})
    log = await run_flow(graph, {"v": 1.0}, db_session)

    assert log.steps[0].handle == "error"
    assert "submaster_slot_error" in log.context


async def test_each_fader_keeps_its_own_memory(db_session):
    from packs.dmx import submasters

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    submasters.reset()
    a, b = _two_scenes(db_session, device.id)

    for scene, slot in ((a, 1), (b, 2)):
        graph = _make_graph({"id": "x", "type": "assign_scene", "data": {"scene_id": scene.id, "slot": slot}})
        await run_flow(graph, {}, db_session)

    assert submasters.assigned(1) == a.id
    assert submasters.assigned(2) == b.id


async def test_scene_colour_prefers_the_fixture_that_explains_most_of_the_memory(db_session):
    """Patch superposé : deux projecteurs à la même adresse lisent les mêmes canaux avec des rôles
    décalés. On prend celui dont la mémoire touche le plus de canaux — c'est celui qui l'explique
    le mieux. Quand la couverture est la MÊME, aucun critère ne peut trancher : les deux lectures
    sont également valides, et seul le patch lui-même lève l'ambiguïté (cf. BUGS.md BUG-059)."""
    from packs.dmx.api import scene_color

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    db_session.add(make_fixture("tri-leds", device.id, 1, {"mode": 0, "red": 1, "green": 2, "blue": 3}))
    db_session.add(make_fixture("PC LED", device.id, 1,
                                {"red": 0, "green": 1, "blue": 2, "white": 3, "amber": 4, "uv": 5}))
    db_session.commit()

    # Les 6 canaux d'un PC LED : il en couvre 6, tri-leds seulement 4 (ch1-4).
    scene = make_scene(name="S", entries=[
        {"device_id": device.id, "channel": c, "value": v}
        for c, v in ((1, 10), (2, 20), (3, 30), (4, 40), (5, 50), (6, 60))
    ])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    stored = domain_entities.scene(db_session, scene.id)
    assert scene_color(db_session, stored) == (10, 20, 30)  # PC LED : ch1/2/3 = R/V/B


async def test_scene_colour_is_stable_whatever_the_reading_order(db_session):
    """Deux projecteurs qui couvrent autant de canaux l'un que l'autre restent ambigus — mais la
    réponse ne doit jamais changer d'un appel à l'autre, sinon un pad changerait de couleur tout
    seul au prochain rafraîchissement."""
    from packs.dmx.api import scene_color

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    db_session.add(make_fixture("A", device.id, 1, {"red": 0, "green": 1, "blue": 2}))
    db_session.add(make_fixture("B", device.id, 1, {"mode": 0, "red": 1, "green": 2, "blue": 3}))
    db_session.commit()

    scene = make_scene(name="S", entries=[{"device_id": device.id, "channel": 2, "value": 187}])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    stored = domain_entities.scene(db_session, scene.id)
    assert scene_color(db_session, stored) == scene_color(db_session, stored)


async def test_an_unreadable_memory_keeps_a_visible_slot_colour(db_session):
    # BUG-059 : un pad noir disparaît de l'écran ET s'éteint sur le contrôleur, alors que
    # l'emplacement reste utilisable.
    from packs.dmx.blocks.color_from_scene import EMPTY_SLOT
    from models import View, Widget

    scene = make_scene(name="Vide", entries=[])
    view = View(name="V")
    db_session.add_all([scene, view])
    db_session.commit()
    db_session.refresh(scene)
    db_session.refresh(view)
    widget = Widget(view_id=view.id, kind="pad", style={"color": "#3b82f6"})
    db_session.add(widget)
    db_session.commit()
    db_session.refresh(widget)

    graph = _make_graph({"id": "c1", "type": "color_from_scene", "data": {"scene_id": scene.id}})
    await run_flow(graph, {"widget_id": widget.id}, db_session)

    db_session.refresh(widget)
    assert widget.style["color"] == EMPTY_SLOT


async def test_a_pad_number_never_reaches_a_widget_of_another_view(db_session):
    """BUG-060 : `pl.widget(3)` cherche l'ID GLOBAL avant le numéro local. Un bloc qui vise un pad
    par son numéro repeignait donc un widget d'une AUTRE vue — celui dont l'id valait ce numéro."""
    from models import View, Widget

    other, mine = View(name="Autre"), View(name="Mienne")
    db_session.add_all([other, mine])
    db_session.commit()
    db_session.refresh(other)
    db_session.refresh(mine)
    # Un widget de l'autre vue dont l'ID GLOBAL vaudra le numéro local visé plus bas.
    victim = Widget(view_id=other.id, kind="pad", style={"color": "#111111"})
    db_session.add(victim)
    db_session.commit()
    db_session.refresh(victim)

    target = Widget(view_id=mine.id, kind="pad", style={"color": "#222222"})
    db_session.add(target)
    db_session.commit()
    db_session.refresh(target)

    scene = make_scene(name="S", entries=[])
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    graph = _make_graph({
        "id": "c1", "type": "color_from_scene",
        "data": {"scene_id": scene.id, "widget_id": str(target.local_no)},
    })
    await run_flow(graph, {"view_id": mine.id, "widget_id": target.id}, db_session)

    db_session.refresh(victim)
    db_session.refresh(target)
    assert victim.style["color"] == "#111111"  # l'autre vue n'a pas bougé
    assert target.style["color"] != "#222222"  # la bonne a été repeinte


async def test_brightness_dims_a_pad_without_losing_its_colour(db_session):
    # Mettre en veilleuse les pads qui ne sont pas en service, sans leur faire perdre la couleur
    # de leur mémoire : c'est elle qui dit ce qu'ils contiennent.
    from models import View, Widget

    device = Device(name="U", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    db_session.add(make_fixture("PC", device.id, 1, {"red": 0, "green": 1, "blue": 2}))
    scene = make_scene(name="Rouge", entries=[{"device_id": device.id, "channel": 1, "value": 200}])
    view = View(name="V")
    db_session.add_all([scene, view])
    db_session.commit()
    db_session.refresh(scene)
    db_session.refresh(view)
    widget = Widget(view_id=view.id, kind="pad", style={})
    db_session.add(widget)
    db_session.commit()
    db_session.refresh(widget)

    async def apply(brightness):
        graph = _make_graph({"id": "c1", "type": "color_from_scene",
                             "data": {"scene_id": scene.id, "brightness": brightness}})
        await run_flow(graph, {"widget_id": widget.id, "view_id": view.id}, db_session)
        db_session.refresh(widget)
        return widget.style["color"]

    assert await apply(100) == "#c80000"  # rouge plein
    assert await apply(25) == "#320000"   # même teinte, en veilleuse
    assert await apply(100) == "#c80000"  # et on peut la rallumer : rien n'est perdu
