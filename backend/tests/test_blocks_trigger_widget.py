"""Bloc « Déclencher un widget » : rejoue l'appui d'un autre widget, même sans vue courante
(comme posé sur une séquence)."""

import runtime_state
from blocks import run_flow
from models import BlockFlow, View, Widget


def _one_block(config: dict) -> dict:
    return {
        "nodes": [{"id": "t", "type": "trigger"}, {"id": "b", "type": "trigger_widget", "data": config}],
        "edges": [{"id": "e", "source": "t", "target": "b"}],
    }


async def test_runs_target_widget_flow_like_a_press(db_session):
    view = View(name="V")
    db_session.add(view)
    db_session.commit()
    target = Widget(view_id=view.id, kind="pad")
    db_session.add(target)
    db_session.commit()
    # toggle_state lit ctx["widget_id"] : vérifie que c'est bien le flow du widget VISÉ qui a tourné.
    db_session.add(
        BlockFlow(
            widget_id=target.id,
            graph_data={
                "nodes": [{"id": "t", "type": "trigger"}, {"id": "s", "type": "toggle_state", "data": {"key": "on"}}],
                "edges": [{"id": "e", "source": "t", "target": "s"}],
            },
        )
    )
    db_session.commit()
    before = runtime_state.get_widget_state(target.id, "on")

    log = await run_flow(_one_block({"widget_id": target.id}), {"trigger_source": "sequence"}, db_session)

    assert [s.error for s in log.steps] == [None]
    assert runtime_state.get_widget_state(target.id, "on") is not before


async def test_missing_widget_gives_readable_error(db_session):
    log = await run_flow(_one_block({"widget_id": 999}), {}, db_session)
    assert log.steps[0].error == "Le widget 999 n'existe plus"

    log = await run_flow(_one_block({}), {}, db_session)
    assert log.steps[0].error == "Aucun widget choisi"


async def test_passes_value_to_target_flow_like_a_fader(db_session, monkeypatch):
    import live

    sent: list[dict] = []

    async def capture(message: dict) -> None:
        sent.append(message)

    monkeypatch.setattr(live, "broadcast", capture)
    view = View(name="V")
    db_session.add(view)
    db_session.commit()
    target = Widget(view_id=view.id, kind="slider")
    db_session.add(target)
    db_session.commit()
    db_session.add(
        BlockFlow(
            widget_id=target.id,
            graph_data={
                "nodes": [
                    {"id": "t", "type": "trigger"},
                    {"id": "s", "type": "script", "data": {"code": "pl.state.set('seen', ctx.get('v'))"}},
                ],
                "edges": [{"id": "e", "source": "t", "target": "s"}],
            },
        )
    )
    db_session.commit()

    await run_flow(_one_block({"widget_id": target.id, "v": 0.3}), {}, db_session)
    assert runtime_state.get("seen") == 0.3
    # Le fader bouge à l'écran, marqué pour que l'enregistreur de séquence ne le reprenne pas.
    assert sent == [{"type": "widget_value", "widget_id": target.id, "v": 0.3, "from_block": True}]

    await run_flow(_one_block({"widget_id": target.id, "v": None}), {}, db_session)
    assert runtime_state.get("seen") is None
    assert len(sent) == 1, "un appui sans valeur ne bouge aucun fader"
