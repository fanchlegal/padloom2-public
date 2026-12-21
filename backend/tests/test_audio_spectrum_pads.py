"""Les cases de spectre : quelle case s'allume, et ce qui part vraiment vers le contrôleur."""

import db
import extensions
import live
from models import View, Widget
from packs.audio import pads


def _cell(
    session, view_id: int, column: int, step: int, channel: str = "principal", columns: int = 8
) -> Widget:
    widget = Widget(
        view_id=view_id,
        kind=pads.KIND,
        style={
            "channel": channel, "columns": columns, "column": column, "step": step,
            "on_color": "#00ff00", "color": "#1a1a1a",
        },
    )
    session.add(widget)
    session.commit()
    session.refresh(widget)
    return widget


def _setup(db_session, monkeypatch) -> tuple[View, list]:
    monkeypatch.setattr(db, "engine", db_session.get_bind())
    pushed: list = []
    monkeypatch.setattr(extensions, "led_set_many", lambda session, entries: pushed.append(entries))
    view = View(project_id=1, name="Spectre")
    db_session.add(view)
    db_session.commit()
    db_session.refresh(view)
    live._connection_views.clear()
    live._connection_views["fake-player"] = view.id
    pads._last.clear()
    return view, pushed


def test_a_cell_lights_when_its_band_reaches_its_step(db_session, monkeypatch):
    view, pushed = _setup(db_session, monkeypatch)
    low = _cell(db_session, view.id, column=1, step=2)  # s'allume à 0,25
    high = _cell(db_session, view.id, column=1, step=8)  # s'allume à 1,0

    pads.push("principal", [0.5] + [0.0] * 29)

    assert pushed == [[(low.id, (0, 255, 0)), (high.id, (26, 26, 26))]]


def test_only_what_changed_is_pushed(db_session, monkeypatch):
    # Une barre qui monte ne bouge que d'une case ou deux : renvoyer les 64 pads à chaque image
    # est très exactement la rafale que BUG-026/BUG-027 interdisent.
    view, pushed = _setup(db_session, monkeypatch)
    first = _cell(db_session, view.id, column=1, step=2)
    _cell(db_session, view.id, column=1, step=8)

    pads.push("principal", [0.5] + [0.0] * 29)
    pushed.clear()
    pads.push("principal", [0.5] + [0.0] * 29)  # rien n'a bougé
    assert pushed == [[]]

    pushed.clear()
    pads.push("principal", [0.1] + [0.0] * 29)  # la barre retombe : une seule case change
    assert pushed == [[(first.id, (26, 26, 26))]]


def test_a_cell_watching_another_group_is_left_alone(db_session, monkeypatch):
    view, pushed = _setup(db_session, monkeypatch)
    _cell(db_session, view.id, column=1, step=1, channel="ambiance")

    pads.push("principal", [1.0] * 30)

    assert pushed == [[]]


def test_nothing_is_pushed_when_no_player_shows_a_view(db_session, monkeypatch):
    view, pushed = _setup(db_session, monkeypatch)
    _cell(db_session, view.id, column=1, step=1)
    live._connection_views.clear()

    pads.push("principal", [1.0] * 30)

    assert pushed == []


def test_a_column_out_of_range_never_lights(db_session, monkeypatch):
    view, pushed = _setup(db_session, monkeypatch)
    stray = _cell(db_session, view.id, column=99, step=1)

    pads.push("principal", [1.0] * 30)

    assert pushed == [[(stray.id, (26, 26, 26))]]
