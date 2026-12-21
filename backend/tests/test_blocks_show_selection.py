"""Le bloc « Éclairer les pads de sélection » : il relit la sélection, il ne devine pas."""

import pytest
from sqlmodel import Session

import live
from blocks import run_flow
from models import BlockFlow, View, Widget
from packs.dmx import state as console_state
from packs.dmx.blocks import show_selection


def setup_function():
    console_state._selected_fixture_ids.clear()


# ── Fonctions pures ─────────────────────────────────────────────────────────


def test_dim_keeps_the_hue_and_lowers_the_brightness():
    assert show_selection._dim("#22c55e", 100) == "#22c55e"
    assert show_selection._dim("#22c55e", 50) == "#11622f"
    assert show_selection._dim("#22c55e", 0) == "#000000"


def test_dim_leaves_an_unreadable_colour_alone():
    assert show_selection._dim("rouge", 50) == "rouge"


def test_fixtures_are_read_from_the_pads_own_blocks():
    flow = {"nodes": [
        {"id": "t", "type": "trigger", "data": {}},
        {"id": "s", "type": "select_fixture", "data": {"fixture_ids": [3, "5"], "mode": "toggle"}},
    ]}
    assert show_selection._fixtures_of(flow) == {3, 5}


def test_a_pad_that_selects_nothing_has_no_fixtures():
    assert show_selection._fixtures_of({"nodes": [{"id": "t", "type": "trigger"}]}) == set()
    assert show_selection._fixtures_of({}) == set()


# ── Le bloc dans un flux ────────────────────────────────────────────────────


def _selection_pad(session: Session, view_id: int, colour: str, fixture_ids: list[int],
                   local_no: int = 1) -> Widget:
    widget = Widget(view_id=view_id, kind="pad", style={"color": colour}, layout={},
                    local_no=local_no)
    session.add(widget)
    session.commit()
    session.refresh(widget)
    session.add(BlockFlow(widget_id=widget.id, graph_data={"nodes": [
        {"id": "t", "type": "trigger", "data": {}},
        {"id": "s", "type": "select_fixture", "data": {"fixture_ids": fixture_ids}},
    ]}))
    session.commit()
    return widget


async def _run(session: Session, view_id: int, first: int, count: int, dim: int = 50) -> dict:
    """Rend {widget_id: couleur poussée à l'écran}."""
    sent: list[dict] = []

    async def capture(message: dict) -> None:
        sent.append(message)

    original, live.broadcast = live.broadcast, capture
    try:
        await run_flow(
            {"nodes": [
                {"id": "t", "type": "trigger", "data": {}},
                {"id": "b", "type": "show_selection",
                 "data": {"first_pad": first, "count": count, "dim": dim}},
            ], "edges": [{"id": "e", "source": "t", "target": "b"}]},
            {"view_id": view_id},
            session,
        )
    finally:
        live.broadcast = original
    return {m["widget_id"]: m["color"] for m in sent if m.get("type") == "widget_color"}


@pytest.mark.asyncio
async def test_only_the_selected_pads_keep_their_full_colour(db_session):
    view = View(name="Live", project_id=1)
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    un = _selection_pad(db_session, view.id, "#22c55e", [1], local_no=1)
    deux = _selection_pad(db_session, view.id, "#3b82f6", [2], local_no=2)
    console_state.select_fixtures([2], "replace")

    colours = await _run(db_session, view.id, un.local_no, 2)

    assert colours[deux.id] == "#3b82f6", "le projecteur sélectionné garde sa pleine couleur"
    assert colours[un.id] == show_selection._dim("#22c55e", 50), "l'autre passe en veilleuse"


@pytest.mark.asyncio
async def test_several_pads_light_up_at_once(db_session):
    view = View(name="Live", project_id=1)
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    un = _selection_pad(db_session, view.id, "#22c55e", [1], local_no=1)
    deux = _selection_pad(db_session, view.id, "#3b82f6", [2], local_no=2)
    console_state.select_fixtures([1, 2], "replace")

    colours = await _run(db_session, view.id, un.local_no, 2)

    assert colours[un.id] == "#22c55e" and colours[deux.id] == "#3b82f6"


@pytest.mark.asyncio
async def test_a_group_pad_lights_only_when_its_whole_group_is_selected(db_session):
    view = View(name="Live", project_id=1)
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    groupe = _selection_pad(db_session, view.id, "#f59e0b", [1, 2])
    console_state.select_fixtures([1], "replace")

    partiel = await _run(db_session, view.id, groupe.local_no, 1)
    assert partiel[groupe.id] == show_selection._dim("#f59e0b", 50)

    console_state.select_fixtures([1, 2], "replace")
    complet = await _run(db_session, view.id, groupe.local_no, 1)
    assert complet[groupe.id] == "#f59e0b"


@pytest.mark.asyncio
async def test_a_pad_that_selects_nothing_is_left_alone(db_session):
    view = View(name="Live", project_id=1)
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    pad = _selection_pad(db_session, view.id, "#22c55e", [1])
    autre = Widget(view_id=view.id, kind="pad", style={"color": "#ffffff"}, layout={},
                   local_no=2)
    db_session.add(autre)
    db_session.commit()
    db_session.refresh(autre)

    colours = await _run(db_session, view.id, pad.local_no, 2)

    assert autre.id not in colours, "un pad sans sélection n'est pas repeint"


@pytest.mark.asyncio
async def test_a_range_longer_than_the_row_does_not_fail(db_session):
    view = View(name="Live", project_id=1)
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    pad = _selection_pad(db_session, view.id, "#22c55e", [1])

    colours = await _run(db_session, view.id, pad.local_no, 8)

    assert set(colours) == {pad.id}
