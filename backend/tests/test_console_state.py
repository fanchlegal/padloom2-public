import runtime_state
from packs.dmx import state as console_state


def setup_function():
    # État global : on repart de zéro avant chaque test pour rester indépendants.
    console_state._selected_fixture_ids.clear()
    console_state._programmer_values.clear()
    console_state._touched.clear()
    runtime_state._widget_toggle_state.clear()


def test_select_fixtures_replace_mode():
    console_state.select_fixtures([1, 2], mode="replace")
    result = console_state.select_fixtures([3], mode="replace")
    assert result == {3}


def test_select_fixtures_add_mode():
    console_state.select_fixtures([1], mode="replace")
    result = console_state.select_fixtures([2, 3], mode="add")
    assert result == {1, 2, 3}


def test_select_fixtures_toggle_mode():
    console_state.select_fixtures([1, 2], mode="replace")
    result = console_state.select_fixtures([2, 3], mode="toggle")
    # 2 était sélectionné -> désélectionné ; 3 ne l'était pas -> sélectionné.
    assert result == {1, 3}


def test_programmer_tracks_touched_channels_only():
    console_state.set_programmer_value(device_id=1, channel=1, value=255)
    console_state.set_programmer_value(device_id=1, channel=2, value=128)

    entries = console_state.touched_entries()
    assert sorted(entries, key=lambda e: e["channel"]) == [
        {"device_id": 1, "channel": 1, "value": 255},
        {"device_id": 1, "channel": 2, "value": 128},
    ]


def test_clear_touched_resets_marker_not_values():
    console_state.set_programmer_value(device_id=1, channel=1, value=255)
    console_state.clear_touched()

    assert console_state.touched_entries() == []
    # La valeur en mémoire reste connue en interne (juste plus "touchée").
    assert console_state._programmer_values[(1, 1)] == 255


def test_toggle_widget_state_flips_and_defaults_to_off():
    assert runtime_state.get_widget_state(1) is False

    assert runtime_state.toggle_widget_state(1) is True
    assert runtime_state.get_widget_state(1) is True

    assert runtime_state.toggle_widget_state(1) is False
    assert runtime_state.get_widget_state(1) is False


def test_toggle_widget_state_is_scoped_per_widget_and_key():
    runtime_state.toggle_widget_state(1, "on")
    assert runtime_state.get_widget_state(1, "on") is True
    assert runtime_state.get_widget_state(2, "on") is False
    assert runtime_state.get_widget_state(1, "autre") is False
