import time

from blocks import run_flow
from blocks.pl import Pl
import runtime_state
from models import BlockFlow, View, Widget


def make_graph(nodes: list[dict], edges: list[dict]) -> dict:
    return {"nodes": nodes, "edges": edges}


async def test_trigger_fires_connected_block(db_session):
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "s1", "type": "script", "data": {"code": "ctx['fired'] = True"}},
        ],
        edges=[{"id": "e1", "source": "t1", "target": "s1"}],
    )
    log = await run_flow(graph, {"v": 1}, db_session)

    assert log.context["fired"] is True
    assert log.context["v"] == 1
    assert [s.type for s in log.steps] == ["script"]


async def test_condition_branches_on_context(db_session):
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "c1", "type": "condition", "data": {"expression": "v > 0"}},
            {"id": "a", "type": "script", "data": {"code": "ctx['branch'] = 'true'"}},
            {"id": "b", "type": "script", "data": {"code": "ctx['branch'] = 'false'"}},
        ],
        edges=[
            {"id": "e1", "source": "t1", "target": "c1"},
            {"id": "e2", "source": "c1", "target": "a", "sourceHandle": "true"},
            {"id": "e3", "source": "c1", "target": "b", "sourceHandle": "false"},
        ],
    )

    log = await run_flow(graph, {"v": 5}, db_session)
    assert log.context["branch"] == "true"

    log = await run_flow(graph, {"v": -5}, db_session)
    assert log.context["branch"] == "false"


async def test_parallel_branches_run_concurrently_not_sequentially(db_session):
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "d1", "type": "delay", "data": {"seconds": 0.05}},
            {"id": "d2", "type": "delay", "data": {"seconds": 0.05}},
        ],
        edges=[
            {"id": "e1", "source": "t1", "target": "d1"},
            {"id": "e2", "source": "t1", "target": "d2"},
        ],
    )

    start = time.monotonic()
    await run_flow(graph, {}, db_session)
    elapsed = time.monotonic() - start

    # Deux delays de 0.05s issus du même trigger : en séquentiel ça ferait ~0.1s,
    # en parallèle ça doit rester proche de 0.05s.
    assert elapsed < 0.09


async def test_unknown_block_type_is_logged_without_crashing(db_session):
    graph = make_graph(
        nodes=[{"id": "t1", "type": "trigger"}, {"id": "x", "type": "does_not_exist"}],
        edges=[{"id": "e1", "source": "t1", "target": "x"}],
    )
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].error == "type de bloc inconnu"


async def test_script_exception_is_logged_without_crashing(db_session):
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "s", "type": "script", "data": {"code": "1 / 0"}},
            {"id": "after", "type": "script", "data": {"code": "ctx['reached'] = True"}},
        ],
        edges=[
            {"id": "e1", "source": "t1", "target": "s"},
            {"id": "e2", "source": "t1", "target": "after"},
        ],
    )
    log = await run_flow(graph, {}, db_session)
    failed = next(s for s in log.steps if s.type == "script" and s.error)
    assert "division" in failed.error.lower() or "zero" in failed.error.lower()
    assert log.context["reached"] is True


async def test_entry_name_only_fires_matching_call_entry_not_trigger(db_session):
    # cf. .dev/DECISIONS.md : un pad peut exposer des "méthodes" nommées
    # (nœuds call_entry) appelables par un autre pad via pl.call(), sans
    # jamais déclencher son point d'entrée normal (trigger) ni une méthode
    # d'un autre nom.
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "normal", "type": "script", "data": {"code": "ctx['normal'] = True"}},
            {"id": "c1", "type": "call_entry", "data": {"name": "allumer"}},
            {"id": "allume", "type": "script", "data": {"code": "ctx['allume'] = True"}},
            {"id": "c2", "type": "call_entry", "data": {"name": "eteindre"}},
            {"id": "eteint", "type": "script", "data": {"code": "ctx['eteint'] = True"}},
        ],
        edges=[
            {"id": "e1", "source": "t1", "target": "normal"},
            {"id": "e2", "source": "c1", "target": "allume"},
            {"id": "e3", "source": "c2", "target": "eteint"},
        ],
    )

    log = await run_flow(graph, {}, db_session, entry_name="allumer")
    assert log.context == {"allume": True}

    log = await run_flow(graph, {}, db_session)
    assert log.context == {"normal": True}


async def test_pl_call_triggers_named_entry_of_another_widget(db_session):
    from packs.dmx import state as console_state

    view = View(name="V")
    db_session.add(view)
    db_session.commit()
    target = Widget(view_id=view.id, kind="pad")
    db_session.add(target)
    db_session.commit()
    # toggle_state lit ctx['widget_id'] : sert ici à vérifier de l'extérieur que
    # pl.call a bien exécuté le flow du widget CIBLE (pas de l'appelant), avec
    # ce widget_id injecté dans son ctx — comme le fait POST /trigger.
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {"id": "c1", "type": "call_entry", "data": {"name": "allumer"}},
            {"id": "toggle", "type": "toggle_state", "data": {"key": "on"}},
        ],
        edges=[{"id": "e1", "source": "c1", "target": "toggle"}],
    )
    db_session.add(BlockFlow(widget_id=target.id, graph_data=graph))
    db_session.commit()

    before = runtime_state.get_widget_state(target.id, "on")

    pl = Pl(db_session)
    await pl.call(target.id, "allumer")

    assert runtime_state.get_widget_state(target.id, "on") is not before


async def test_pl_call_local_resolves_widget_id_within_current_view(db_session):
    from packs.dmx import state as console_state

    view = View(name="V")
    db_session.add(view)
    db_session.commit()
    other = Widget(view_id=view.id, kind="pad", local_no=1)
    target = Widget(view_id=view.id, kind="pad", local_no=2)
    db_session.add_all([other, target])
    db_session.commit()
    graph = make_graph(
        nodes=[
            {"id": "c1", "type": "call_entry", "data": {"name": "allumer"}},
            {"id": "toggle", "type": "toggle_state", "data": {"key": "on"}},
        ],
        edges=[{"id": "e1", "source": "c1", "target": "toggle"}],
    )
    db_session.add(BlockFlow(widget_id=target.id, graph_data=graph))
    db_session.commit()

    before = runtime_state.get_widget_state(target.id, "on")

    pl = Pl(db_session, view_id=view.id)
    assert pl.widget_id(2) == target.id
    await pl.call_local(2, "allumer")

    assert runtime_state.get_widget_state(target.id, "on") is not before


def test_pl_widget_id_raises_when_local_no_not_found(db_session):
    view = View(name="V")
    db_session.add(view)
    db_session.commit()

    pl = Pl(db_session, view_id=view.id)
    try:
        pl.widget_id(99)
        assert False, "devait lever ValueError"
    except ValueError:
        pass


def test_pl_widget_id_raises_without_a_current_view(db_session):
    pl = Pl(db_session)  # view_id non fourni
    try:
        pl.widget_id(1)
        assert False, "devait lever ValueError"
    except ValueError:
        pass


async def test_http_call_reports_error_on_connection_failure(db_session):
    graph = make_graph(
        nodes=[
            {"id": "t1", "type": "trigger"},
            {
                "id": "h",
                "type": "http_call",
                "data": {"method": "GET", "url": "http://127.0.0.1:1"},
            },
        ],
        edges=[{"id": "e1", "source": "t1", "target": "h"}],
    )
    log = await run_flow(graph, {}, db_session)
    assert log.steps[0].handle == "error"
    assert "http_error" in log.context
