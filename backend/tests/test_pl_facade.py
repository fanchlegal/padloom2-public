"""La façade `pl` telle qu'un script de François la voit (tâche R5).

Ce qui est vérifié ici, c'est la promesse : « depuis le code d'un bloc, accéder facilement à
tout » — et surtout **par nom**, parce qu'un id en dur ne survit pas à un réimport de projet.
"""

import pytest
from sqlmodel import Session

import runtime_state
from blocks.pl import Pl
from errors import NotFoundError
from models import Binding, BlockFlow, Device, Entity, View, Widget


@pytest.fixture
def scene(db_session: Session) -> dict:
    """Deux vues, trois widgets, un flow, une entité, un périphérique."""
    lecture = View(name="Lecture", project_id=1)
    reglages = View(name="Réglages", project_id=1)
    db_session.add_all([lecture, reglages])
    db_session.commit()

    go = Widget(view_id=lecture.id, local_no=1, kind="pad", style={"label": "GO"}, layout={"col": 1})
    fader = Widget(view_id=lecture.id, local_no=2, kind="slider", style={"label": "Master"})
    autre = Widget(view_id=reglages.id, local_no=1, kind="pad", style={"label": "Reset"})
    db_session.add_all([go, fader, autre])
    db_session.commit()

    db_session.add(Binding(widget_id=go.id, kind="midi", config={"note": 36}))
    db_session.add(
        BlockFlow(
            widget_id=go.id,
            graph_data={"nodes": [{"id": "t", "type": "trigger"}], "edges": []},
        )
    )
    db_session.add(Entity(kind="scene", name="Noir", project_id=1, data={"entries": [1, 2]}))
    db_session.add(Device(name="Régie", kind="osc", project_id=1, config={"host": "10.0.0.2"}))
    db_session.commit()

    return {"lecture": lecture.id, "reglages": reglages.id, "go": go.id, "fader": fader.id}


@pytest.fixture
def pl(db_session: Session, scene: dict) -> Pl:
    return Pl(db_session, view_id=scene["lecture"], widget_id=scene["go"])


def test_view_resolves_by_name_and_defaults_to_the_current_one(pl: Pl, scene: dict):
    assert pl.view().name == "Lecture"
    assert pl.view("Réglages").id == scene["reglages"]
    assert pl.view(scene["reglages"]).name == "Réglages"


def test_views_lists_the_current_project_sorted_by_name(pl: Pl):
    assert [v.name for v in pl.views()] == ["Lecture", "Réglages"]


def test_widget_resolves_by_global_id_local_no_and_label(pl: Pl, scene: dict):
    assert pl.widget(scene["fader"]).kind == "slider"
    assert pl.widget("Master").id == scene["fader"]
    # `local_no` 2 dans la vue courante, une fois qu'aucun widget ne porte l'id 2… ici l'id 2
    # existe, donc on passe explicitement par la vue pour lever l'ambiguïté.
    assert pl.widget(2, view="Lecture").id == scene["fader"]


def test_widget_exposes_style_layout_bindings_and_flow(pl: Pl, scene: dict):
    go = pl.widget(scene["go"])
    assert go.style["label"] == "GO"
    assert go.layout == {"col": 1}
    assert [b["kind"] for b in go.bindings] == ["midi"]
    assert go.flow["nodes"][0]["type"] == "trigger"
    assert pl.flow(scene["go"]) == go.flow


def test_widget_without_flow_reads_an_empty_graph_rather_than_failing(pl: Pl, scene: dict):
    assert pl.widget(scene["fader"]).flow == {"nodes": [], "edges": []}


def test_style_read_is_a_copy_and_set_persists(pl: Pl, db_session: Session, scene: dict):
    go = pl.widget(scene["go"])
    go.style["label"] = "modifié dans le vide"
    assert pl.widget(scene["go"]).style["label"] == "GO"

    go.set(label="PARTIR", color="#ff0000")
    db_session.expire_all()
    stored = db_session.get(Widget, scene["go"])
    assert stored.style == {"label": "PARTIR", "color": "#ff0000"}


def test_widgets_of_a_view_are_ordered_and_filterable_by_kind(pl: Pl):
    assert [w.name for w in pl.view().widgets()] == ["GO", "Master"]
    assert [w.kind for w in pl.view().widgets(kind="slider")] == ["slider"]


def test_widget_of_another_view_is_not_reachable_by_label_from_here(pl: Pl):
    with pytest.raises(NotFoundError):
        pl.view().widget("Reset")
    assert pl.view("Réglages").widget("Reset").kind == "pad"


def test_entity_and_device_resolve_by_name_and_come_back_flat(pl: Pl):
    scene_row = pl.entity("scene", "Noir")
    assert scene_row["name"] == "Noir" and scene_row["entries"] == [1, 2]
    assert pl.entity("scene", scene_row["id"])["name"] == "Noir"
    assert pl.device("Régie")["host"] == "10.0.0.2"
    assert [e["name"] for e in pl.entities("scene")] == ["Noir"]
    assert [d["name"] for d in pl.devices(kind="osc")] == ["Régie"]


def test_an_unknown_name_says_so_instead_of_returning_nothing(pl: Pl):
    with pytest.raises(NotFoundError):
        pl.entity("scene", "Plein feu")
    with pytest.raises(NotFoundError):
        pl.view("Inexistante")


def test_an_ambiguous_name_is_an_error_not_an_arbitrary_choice(pl: Pl, db_session: Session):
    db_session.add(Entity(kind="scene", name="Noir", project_id=1, data={}))
    db_session.commit()
    with pytest.raises(ValueError, match="2 correspondances"):
        pl.entity("scene", "Noir")


def test_widgets_bound_to_finds_every_widget_carrying_that_trigger(pl: Pl, scene: dict):
    assert [w.id for w in pl.widgets_bound_to("midi")] == [scene["go"]]
    assert pl.widgets_bound_to("osc") == []


async def test_emit_targets_the_current_widget_by_default(pl: Pl, scene: dict, monkeypatch):
    sent = []
    monkeypatch.setattr("live.broadcast", _capture(sent))

    await pl.emit(command="set_remaining", seconds=30)
    await pl.widget(scene["fader"]).emit("reset")
    await pl.widget(scene["fader"]).color("#00ff00")
    await pl.view("Réglages").show()

    assert sent[0] == {
        "type": "widget_command",
        "widget_id": scene["go"],
        "command": "set_remaining",
        "payload": {"seconds": 30},
    }
    assert sent[1]["widget_id"] == scene["fader"] and sent[1]["command"] == "reset"
    assert sent[2] == {"type": "widget_color", "widget_id": scene["fader"], "color": "#00ff00"}
    assert sent[3] == {"type": "view_changed", "view_id": scene["reglages"]}


async def test_emit_without_a_current_widget_says_which_argument_manque(db_session: Session):
    with pytest.raises(ValueError, match="widget_id"):
        await Pl(db_session).emit(command="x")


def test_state_scopes_itself_on_the_running_flow(pl: Pl, scene: dict):
    runtime_state.clear()
    pl.state.set("banque", 2, scope="view")
    pl.state.set("banque", 9, scope="widget")

    assert pl.state.get("banque", scope="view") == 2
    assert pl.state.get("banque", scope="widget") == 9
    assert pl.state.get("banque") is None, "la portée globale reste distincte"
    assert runtime_state.get("banque", scope="view", scope_id=scene["lecture"]) == 2

    assert pl.state.toggle("aveugle") is True
    assert pl.state.toggle("aveugle") is False
    runtime_state.clear()
    runtime_state.clear("view", scene["lecture"])
    runtime_state.clear("widget", scene["go"])


def test_state_still_exposes_the_helpers_blocks_already_use(pl: Pl):
    assert pl.state.next_step("test-r5", 3, loop=True) == 1
    assert pl.state.next_step("test-r5", 3, loop=True) == 2
    runtime_state.reset_steps("test-r5")


def test_blocks_catalogue_is_readable_from_a_script(pl: Pl):
    kinds = [b["kind"] for b in pl.blocks()]
    assert "script" in kinds and kinds == sorted(kinds)
    assert "async def run" in pl.block("script")["source"]


async def test_trigger_and_call_run_the_target_flow(pl: Pl, db_session: Session, scene: dict):
    # Un flow qui pose une trace : un point d'entrée nommé et le déclencheur normal écrivent
    # deux marqueurs différents, pour vérifier que `.call()` ne réveille pas tout le flow.
    runtime_state.clear()
    db_session.add(
        BlockFlow(
            widget_id=scene["fader"],
            graph_data={
                "nodes": [
                    {"id": "t", "type": "trigger"},
                    {"id": "e", "type": "call_entry", "data": {"name": "reset"}},
                    {"id": "s1", "type": "script", "data": {"code": "pl.state.set('trace', 'trigger')"}},
                    {"id": "s2", "type": "script", "data": {"code": "pl.state.set('trace', 'reset')"}},
                ],
                "edges": [
                    {"id": "e1", "source": "t", "target": "s1"},
                    {"id": "e2", "source": "e", "target": "s2"},
                ],
            },
        )
    )
    db_session.commit()

    await pl.widget(scene["fader"]).trigger()
    assert runtime_state.get("trace") == "trigger"

    await pl.widget(scene["fader"]).call("reset")
    assert runtime_state.get("trace") == "reset"
    runtime_state.clear()


def _capture(sink: list):
    async def fake_broadcast(message):
        sink.append(message)

    return fake_broadcast


# --- construction : ce qu'un script de macro pose lui-même ----------------------------


def test_create_view_puts_its_kwargs_in_the_canvas_config(pl: Pl):
    view = pl.create_view("Show", cols=9, rows=11, cell_size=62, gap=6)
    assert view.canvas_config == {"cols": 9, "rows": 11, "cell_size": 62, "gap": 6}
    assert view.project_id == 1  # celui de la vue courante, sans qu'on le précise
    assert pl.view("Show").id == view.id


def test_create_view_completes_a_grid_but_not_a_free_canvas(pl: Pl):
    grid = pl.create_view("Grille", cols=12, rows=4)
    assert grid.canvas_config == {"cols": 12, "rows": 4, "cell_size": 100, "gap": 12}
    assert pl.create_view("Nue").canvas_config == {"cols": 8, "rows": 6, "cell_size": 100, "gap": 12}
    free = pl.create_view("Libre", canvas_mode="free", width=800, height=600)
    assert free.canvas_config == {"width": 800, "height": 600}


def test_create_view_replace_drops_the_namesake_and_its_widgets(pl: Pl, db_session: Session):
    first = pl.create_view("Show")
    pl.create_widget(first, "pad", {"label": "vieux"}, col=0, row=0)
    second = pl.create_view("Show", replace=True)

    # Une seule vue de ce nom, et elle est vide : les widgets de l'ancienne sont partis avec
    # elle, c'est ce qui rend une macro rejouable.
    assert [v.id for v in pl.views() if v.name == "Show"] == [second.id]
    assert second.widgets() == []
    assert db_session.exec(select_widgets_of(first.id)).all() == []


def test_create_widget_assigns_the_next_local_no(pl: Pl, scene: dict):
    view = pl.create_view("Show")
    first = pl.create_widget(view, "pad", {"label": "GO"}, col=0, row=1)
    second = pl.create_widget(view, "slider", col=1, row=1)

    assert (first.local_no, second.local_no) == (1, 2)
    assert first.style == {"label": "GO"}
    assert first.layout == {"col": 0, "row": 1}
    assert second.kind == "slider"
    # Sur une vue qui a déjà des widgets, on ne réattribue jamais un numéro pris.
    assert pl.create_widget(scene["lecture"], "pad").local_no == 3


def test_set_flow_chains_the_blocks_behind_the_trigger(pl: Pl):
    pad = pl.create_widget(pl.create_view("Show"), "pad")
    pl.set_flow(pad, [("delay", {"seconds": 1}), ("panic", {})])

    graph = pad.flow
    assert [n["type"] for n in graph["nodes"]] == ["trigger", "delay", "panic"]
    assert graph["nodes"][1]["data"] == {"seconds": 1}
    assert [(e["source"], e["target"]) for e in graph["edges"]] == [("t", "n0"), ("n0", "n1")]
    # Sans 3e élément, aucune arête ne nomme de sortie : on part de la sortie par défaut.
    assert all("sourceHandle" not in e for e in graph["edges"])


def test_set_flow_third_element_names_the_output_the_chain_leaves_from(pl: Pl):
    pad = pl.create_widget(pl.create_view("Show"), "pad")
    pl.set_flow(pad, [("condition", {"expression": "v > 0"}, "true"), ("panic", {})])

    edges = {(e["source"], e["target"]): e.get("sourceHandle") for e in pad.flow["edges"]}
    assert edges == {("t", "n0"): None, ("n0", "n1"): "true"}


def test_bind_attaches_a_trigger_the_core_does_not_validate(pl: Pl):
    pad = pl.create_widget(pl.create_view("Show"), "pad")
    binding = pl.bind(pad, "midi", device_id=7, message="note", note=32, channel=0)

    assert binding["kind"] == "midi"
    assert binding["config"] == {"device_id": 7, "message": "note", "note": 32, "channel": 0}
    assert pad.bindings == [{"id": binding["id"], "kind": "midi", "config": binding["config"]}]
    assert [w.id for w in pl.widgets_bound_to("midi")] == [pl.widget("GO").id, pad.id]


def test_delete_widget_takes_its_flow_and_bindings_with_it(pl: Pl, db_session: Session):
    pad = pl.create_widget(pl.create_view("Show"), "pad")
    pl.set_flow(pad, [("panic", {})])
    pl.bind(pad, "midi", note=1)
    widget_id = pad.id

    pl.delete_widget(widget_id)

    assert db_session.get(Widget, widget_id) is None
    assert db_session.exec(select_flow(widget_id)).first() is None
    assert db_session.exec(select_binding(widget_id)).first() is None


def test_project_id_given_to_pl_wins_when_there_is_no_current_view(db_session: Session):
    """Le cas d'une macro : lancée depuis sa page, elle n'a pas de vue courante — c'est son
    propre projet qui doit servir de défaut, pas le projet 1 du service."""
    from models import Project

    db_session.add(Project(id=2, name="Autre"))
    db_session.commit()

    pl = Pl(db_session, project_id=2)
    assert pl.create_view("Show").project_id == 2
    assert Pl(db_session).create_view("Sans projet").project_id == 1  # défaut du service


def select_flow(widget_id: int):
    from sqlmodel import select

    return select(BlockFlow).where(BlockFlow.widget_id == widget_id)


def select_binding(widget_id: int):
    from sqlmodel import select

    return select(Binding).where(Binding.widget_id == widget_id)


def select_widgets_of(view_id: int):
    from sqlmodel import select

    return select(Widget).where(Widget.view_id == view_id)


def test_create_entity_goes_through_the_kind_declared_by_a_pack(pl: Pl, db_session: Session):
    created = pl.create_entity("scene", "Mém 1", entries=[{"device_id": 1, "channel": 2, "value": 255}])

    assert created["name"] == "Mém 1"
    assert created["kind"] == "scene"
    assert created["project_id"] == 1  # celui de la vue courante, sans qu'on le précise
    assert created["entries"] == [{"device_id": 1, "channel": 2, "value": 255}]
    assert pl.entity("scene", "Mém 1")["id"] == created["id"]


def test_update_entity_replaces_the_data_instead_of_merging_it(pl: Pl):
    """La règle de `PATCH /api/entities` — une clé supprimée doit pouvoir s'exprimer. C'est
    l'inverse de `widget.set()`, qui fusionne : la différence est documentée dans docs/pl.md."""
    pl.create_entity("scene", "Mém 1", entries=[1, 2], note="à revoir")

    pl.update_entity("scene", "Mém 1", entries=[3])
    entity = pl.entity("scene", "Mém 1")
    assert entity["entries"] == [3]
    assert "note" not in entity  # remplacé, pas fusionné

    # Sans kwargs, seul le nom change : les données ne sont pas écrasées par un dict vide.
    pl.update_entity("scene", "Mém 1", name="Ouverture")
    assert pl.entity("scene", "Ouverture")["entries"] == [3]


def test_delete_entity_by_name(pl: Pl):
    pl.create_entity("scene", "Jetable")
    pl.delete_entity("scene", "Jetable")

    with pytest.raises(NotFoundError):
        pl.entity("scene", "Jetable")


def test_an_ambiguous_entity_name_is_an_error_not_a_guess(pl: Pl):
    pl.create_entity("scene", "Doublon")
    pl.create_entity("scene", "Doublon")

    with pytest.raises(ValueError, match="2 correspondances"):
        pl.delete_entity("scene", "Doublon")
