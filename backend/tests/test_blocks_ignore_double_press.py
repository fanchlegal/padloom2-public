import asyncio

import pytest

import runtime_state
from blocks import run_flow


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Une horloge qu'on avance à la main : `clock[0] += 0.5`."""
    runtime_state.clear()
    now = [1000.0]

    class _Time:
        monotonic = staticmethod(lambda: now[0])

    from blocks import library

    monkeypatch.setitem(library._runners["ignore_double_press"].__globals__, "time", _Time)
    yield now
    runtime_state.clear()


def _graph(*seconds: float) -> dict:
    """Un déclencheur, et un bloc par durée, chacun sur sa branche."""
    nodes = [{"id": "t", "type": "trigger"}]
    edges = []
    for i, value in enumerate(seconds):
        nodes.append({"id": f"b{i}", "type": "ignore_double_press", "data": {"seconds": value}})
        edges.append({"id": f"e{i}", "source": "t", "target": f"b{i}"})
    return {"nodes": nodes, "edges": edges}


async def _press(session, graph=None, widget_id: int | None = 1, **ctx) -> list[str]:
    log = await run_flow(graph or _graph(1), {"widget_id": widget_id, **ctx}, session)
    assert all(step.error is None for step in log.steps), log.steps
    return [step.handle for step in log.steps]


async def test_second_press_is_ignored_until_the_delay_has_passed(db_session, clock):
    assert await _press(db_session) == ["passed"]
    clock[0] += 0.6
    assert await _press(db_session) == ["ignored"]
    # La durée part de l'appui passé : un appui ignoré ne la prolonge pas.
    clock[0] += 0.5
    assert await _press(db_session) == ["passed"]


async def test_two_pads_do_not_share_their_presses(db_session):
    assert await _press(db_session, widget_id=1) == ["passed"]
    assert await _press(db_session, widget_id=2) == ["passed"]


async def test_simultaneous_presses_let_only_one_through(db_session):
    results = await asyncio.gather(*(_press(db_session) for _ in range(5)))
    assert sorted(r[0] for r in results) == ["ignored"] * 4 + ["passed"]


async def test_release_follows_its_press(db_session, clock):
    assert await _press(db_session, v=1.0) == ["passed"]
    assert await _press(db_session, v=0.0) == ["passed"]
    clock[0] += 0.2
    assert await _press(db_session, v=1.0) == ["ignored"]
    assert await _press(db_session, v=0.0) == ["ignored"]
    # Le suivant repart normalement, sans relâchement en retard d'un cran.
    clock[0] += 2
    assert await _press(db_session, v=1.0) == ["passed"]
    clock[0] += 30  # un flash tenu longtemps
    assert await _press(db_session, v=0.0) == ["passed"]


async def test_a_bounce_while_held_never_swallows_the_release(db_session):
    # Deux appuis (rebond, ou souris et contrôleur ensemble) puis un seul relâchement.
    assert await _press(db_session, v=1.0) == ["passed"]
    assert await _press(db_session, v=1.0) == ["ignored"]
    assert await _press(db_session, v=0.0) == ["passed"]


async def test_release_without_a_known_press_passes(db_session):
    # Serveur redémarré doigt posé, ou pad qui n'écoute que le relâchement.
    assert await _press(db_session, v=0.0) == ["passed"]
    assert await _press(db_session, v=0.0) == ["passed"]


async def test_two_blocks_on_one_pad_see_the_same_press(db_session, clock):
    assert await _press(db_session, _graph(1, 1)) == ["passed", "passed"]
    assert await _press(db_session, _graph(1, 1)) == ["ignored", "ignored"]


async def test_each_duration_counts_on_its_own(db_session, clock):
    assert await _press(db_session, _graph(1, 5)) == ["passed", "passed"]
    clock[0] += 2
    assert await _press(db_session, _graph(1, 5)) == ["passed", "ignored"]


@pytest.mark.parametrize("seconds", [0, None, ""])
async def test_without_a_duration_nothing_is_ignored(db_session, seconds):
    assert await _press(db_session, _graph(seconds)) == ["passed"]
    assert await _press(db_session, _graph(seconds)) == ["passed"]


async def test_outside_a_widget_everything_passes(db_session):
    assert await _press(db_session, widget_id=None) == ["passed"]
    assert await _press(db_session, widget_id=None) == ["passed"]
