import asyncio
import socket

import mido
import pytest

import live
from packs.midi import dispatch as midi_dispatch
from factories import make_binding
from models import BlockFlow, Device, View, Widget
from packs.dmx import transport as dmx


def setup_function():
    live._connection_views.clear()
    midi_dispatch._learn_waiters.clear()
    midi_dispatch._last_cc_dispatch.clear()
    midi_dispatch._last_cc_message.clear()
    for timer in midi_dispatch._pending_cc_flush.values():
        timer.cancel()
    midi_dispatch._pending_cc_flush.clear()
    midi_dispatch._last_known_cc_value.clear()


def _make_midi_device(session, port_name="Fake Port") -> Device:
    device = Device(name="Contrôleur test", kind="midi", config={"port_name": port_name})
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def _make_dmx_device(session) -> Device:
    device = Device(
        name="Univers test", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0}
    )
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def _make_view(session, name="Vue test") -> View:
    view = View(name=name)
    session.add(view)
    session.commit()
    session.refresh(view)
    return view


def _make_bound_widget_sending_dmx(session, view_id: int, binding: dict, dmx_device_id: int, value: int) -> Widget:
    widget = Widget(view_id=view_id, kind="pad")
    session.add(widget)
    session.commit()
    session.refresh(widget)
    session.add(make_binding(widget.id, binding))
    session.commit()
    flow = BlockFlow(
        widget_id=widget.id,
        graph_data={
            "nodes": [
                {"id": "t1", "type": "trigger"},
                {
                    "id": "d1",
                    "type": "dmx_channels",
                    "data": {"device_id": dmx_device_id, "channels": [{"channel": 1, "source": "fixed", "value": value}]},
                },
            ],
            "edges": [{"id": "e1", "source": "t1", "target": "d1"}],
        },
    )
    session.add(flow)
    session.commit()
    return widget


def _listen_artnet() -> socket.socket:
    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(0.3)
    return recv


# ── Fonctions pures ─────────────────────────────────────────────────────────


def test_is_press_true_for_note_on_with_velocity():
    assert midi_dispatch._is_press(mido.Message("note_on", note=60, velocity=100)) is True


def test_is_press_false_for_note_off_and_zero_velocity():
    assert midi_dispatch._is_press(mido.Message("note_off", note=60)) is False
    assert midi_dispatch._is_press(mido.Message("note_on", note=60, velocity=0)) is False


def test_is_press_true_for_control_change_even_at_zero():
    # BUG-028 : un fader/knob descendu à fond envoie value=0 — une position
    # réelle, pas un "relâchement" comme pour une note. Avant ce correctif,
    # value=0 était traité comme un relâchement et jamais dispatché : un
    # fader tiré rapidement à fond ne s'affichait jamais à 0 à l'écran.
    assert midi_dispatch._is_press(mido.Message("control_change", control=5, value=0)) is True
    assert midi_dispatch._is_press(mido.Message("control_change", control=5, value=100)) is True


def test_signature_and_matches_for_note():
    binding = {"device_id": 1, "message": "note", "note": 60, "channel": 0}
    sig = midi_dispatch._signature(mido.Message("note_on", note=60, velocity=100, channel=0))
    assert midi_dispatch._matches(binding, {1}, sig) is True
    assert midi_dispatch._matches(binding, {2}, sig) is False  # mauvais device
    # Plusieurs Devices peuvent représenter le même port physique dans des projets différents
    # (BUG-041) : matche dès que le device_id du binding fait partie de l'ensemble.
    assert midi_dispatch._matches(binding, {2, 1}, sig) is True


def test_signature_and_matches_for_control_change():
    binding = {"device_id": 1, "message": "control_change", "controller": 5, "channel": 0}
    sig = midi_dispatch._signature(mido.Message("control_change", control=5, value=100, channel=0))
    assert midi_dispatch._matches(binding, {1}, sig) is True


async def test_on_message_ignores_realtime_message_types(monkeypatch):
    # Certains contrôleurs (dont l'APC mini mk2) envoient en continu des messages
    # temps réel (clock, active sensing...) — jamais traversés vers l'event loop,
    # mesure de prudence cf. .dev/BUGS.md BUG-008.
    calls = []
    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", lambda coro, loop: calls.append(coro))
    midi_dispatch.configure(asyncio.get_running_loop())

    midi_dispatch._on_message("Fake Port", mido.Message("clock"))
    midi_dispatch._on_message("Fake Port", mido.Message("songpos"))

    assert calls == []


class _FakeFuture:
    def add_done_callback(self, callback):
        pass


async def test_on_message_forwards_note_and_control_change(monkeypatch):
    calls = []

    def fake_run_coroutine_threadsafe(coro, loop):
        calls.append(coro)
        coro.close()
        return _FakeFuture()

    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", fake_run_coroutine_threadsafe)
    midi_dispatch.configure(asyncio.get_running_loop())

    midi_dispatch._on_message("Fake Port", mido.Message("note_on", note=1, velocity=1))
    midi_dispatch._on_message("Fake Port", mido.Message("control_change", control=1, value=1))

    assert len(calls) == 2


async def test_on_message_throttles_a_burst_of_control_change_on_the_same_control(monkeypatch):
    # Bug réel (cf. .dev/BUGS.md BUG-008) : une rafale de CC pendant un geste
    # rapide sur un fader physique ouvrait une session DB par message, jusqu'à
    # saturer le pool de connexions et geler tout le serveur. Un seul dispatch
    # doit passer par fenêtre de _CC_THROTTLE_SECONDS pour un même contrôle.
    calls = []

    def fake_run_coroutine_threadsafe(coro, loop):
        calls.append(coro)
        coro.close()
        return _FakeFuture()

    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", fake_run_coroutine_threadsafe)
    midi_dispatch.configure(asyncio.get_running_loop())
    midi_dispatch._last_cc_dispatch.clear()

    for value in range(1, 11):
        midi_dispatch._on_message("Fake Port", mido.Message("control_change", control=48, value=value))

    assert len(calls) == 1  # les 9 suivants tombent dans la même fenêtre de throttle


async def test_on_message_flushes_the_last_throttled_value_once_the_window_elapses(monkeypatch):
    # BUG-028 : la dernière valeur d'une rafale throttlée (ex. value=0, fader
    # lâché à fond) ne doit jamais être perdue — un timer la rattrape une fois
    # la fenêtre de throttle passée si rien de plus récent n'est arrivé.
    calls = []

    def fake_run_coroutine_threadsafe(coro, loop):
        calls.append(coro)
        coro.close()
        return _FakeFuture()

    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", fake_run_coroutine_threadsafe)
    midi_dispatch.configure(asyncio.get_running_loop())

    for value in [30, 20, 10, 0]:
        midi_dispatch._on_message("Fake Port", mido.Message("control_change", control=48, value=value))

    assert len(calls) == 1  # seule la première (value=30) passe immédiatement
    await asyncio.sleep(midi_dispatch._CC_THROTTLE_SECONDS * 2)
    assert len(calls) == 2  # le timer de rattrapage a envoyé la dernière valeur (0), pas perdue


async def test_on_message_never_throttles_control_change_on_different_controls(monkeypatch):
    calls = []

    def fake_run_coroutine_threadsafe(coro, loop):
        calls.append(coro)
        coro.close()
        return _FakeFuture()

    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", fake_run_coroutine_threadsafe)
    midi_dispatch.configure(asyncio.get_running_loop())
    midi_dispatch._last_cc_dispatch.clear()

    midi_dispatch._on_message("Fake Port", mido.Message("control_change", control=48, value=1))
    midi_dispatch._on_message("Fake Port", mido.Message("control_change", control=49, value=1))

    assert len(calls) == 2  # deux faders differents, aucun ne doit etre retenu


async def test_handle_broadcasts_widget_value_for_control_change_but_not_for_note(db_session, monkeypatch):
    # Un fader/knob physique bougé doit se refléter en direct sur le widget à
    # l'écran (signalé par François) — mais pas un simple appui de pad (note),
    # qui n'a pas de "position" continue à afficher.
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    cc_widget = _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "control_change", "controller": 7, "channel": 0},
        dmx_device.id,
        100,
    )
    note_widget = _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "note", "note": 20, "channel": 0},
        dmx_device.id,
        100,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    broadcasts = []

    async def fake_broadcast(message):
        broadcasts.append(message)

    monkeypatch.setattr("live.broadcast", fake_broadcast)

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("control_change", control=7, value=64, channel=0))
        recv.recvfrom(1024)
        cc_broadcasts, broadcasts[:] = list(broadcasts), []

        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=20, velocity=64, channel=0))
        recv.recvfrom(1024)
        note_broadcasts = list(broadcasts)
    finally:
        recv.close()

    assert {"type": "widget_value", "widget_id": cc_widget.id, "v": 64 / 127} in cc_broadcasts
    assert not any(m["type"] == "widget_value" for m in note_broadcasts)
    assert any(m["type"] == "widget_triggered" and m["widget_id"] == note_widget.id for m in note_broadcasts)


async def test_handle_broadcasts_widget_value_zero_for_a_fader_pulled_to_minimum(db_session, monkeypatch):
    # BUG-028 : un control_change à value=0 (fader tiré à fond) était traité
    # comme un relâchement et jamais dispatché — le widget restait bloqué sur
    # sa dernière valeur non nulle au lieu d'afficher 0.
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    cc_widget = _make_bound_widget_sending_dmx(
        db_session, view.id,
        {"device_id": midi_device.id, "message": "control_change", "controller": 7, "channel": 0},
        dmx_device.id, 100,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    broadcasts = []

    async def fake_broadcast(message):
        broadcasts.append(message)

    monkeypatch.setattr("live.broadcast", fake_broadcast)

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("control_change", control=7, value=0, channel=0))
        recv.recvfrom(1024)
    finally:
        recv.close()

    assert {"type": "widget_value", "widget_id": cc_widget.id, "v": 0.0} in broadcasts


async def test_resync_fader_values_broadcasts_last_known_value_after_a_real_move(db_session, monkeypatch):
    # BUG-029 : un Player qui s'ouvre (ou recharge) après qu'un fader a déjà
    # été bougé doit retrouver sa vraie position, pas rester sur la valeur par
    # défaut tant qu'on ne le retouche pas.
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    cc_widget = _make_bound_widget_sending_dmx(
        db_session, view.id,
        {"device_id": midi_device.id, "message": "control_change", "controller": 7, "channel": 0},
        dmx_device.id, 100,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("control_change", control=7, value=64, channel=0))
        recv.recvfrom(1024)
    finally:
        recv.close()

    broadcasts = []

    async def fake_broadcast(message):
        broadcasts.append(message)

    monkeypatch.setattr("live.broadcast", fake_broadcast)

    await midi_dispatch.resync_fader_values(db_session, view.id)

    assert broadcasts == [{"type": "widget_value", "widget_id": cc_widget.id, "v": 64 / 127}]


async def test_resync_fader_values_skips_controls_never_moved(db_session, monkeypatch):
    midi_device = _make_midi_device(db_session)
    view = _make_view(db_session)
    from models import Widget as WidgetModel

    widget = WidgetModel(view_id=view.id, kind="slider")
    db_session.add(widget)
    db_session.commit()
    db_session.refresh(widget)
    db_session.add(
        make_binding(
            widget.id,
            {"device_id": midi_device.id, "message": "control_change", "controller": 99, "channel": 0},
        )
    )
    db_session.commit()

    broadcasts = []

    async def fake_broadcast(message):
        broadcasts.append(message)

    monkeypatch.setattr("live.broadcast", fake_broadcast)

    await midi_dispatch.resync_fader_values(db_session, view.id)

    assert broadcasts == []


# ── Dispatch (_handle) : base isolée par test, vrai envoi DMX/socket réelle ─


async def test_handle_triggers_the_bound_widget_flow_with_a_real_dmx_send(db_session):
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0},
        dmx_device.id,
        222,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=100, channel=0))
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[18] == 222


async def test_handle_sets_trigger_source_to_midi_and_routes_accordingly(db_session):
    # INPUTS-01 : ctx["trigger_source"] == "midi" pour un appui physique, lu par
    # le bloc route_by_trigger_source — vérifié par un vrai paquet Art-Net sorti
    # de sa branche "midi" (pas "http"/"autre"), même méthode que le reste de ce
    # fichier (pas de mock du côté DMX).
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    widget = Widget(view_id=view.id, kind="pad")
    db_session.add(widget)
    db_session.commit()
    db_session.refresh(widget)
    db_session.add(
        make_binding(widget.id, {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0})
    )
    db_session.commit()
    flow = BlockFlow(
        widget_id=widget.id,
        graph_data={
            "nodes": [
                {"id": "t1", "type": "trigger"},
                {"id": "r1", "type": "route_by_trigger_source"},
                {
                    "id": "d1",
                    "type": "dmx_channels",
                    "data": {
                        "device_id": dmx_device.id,
                        "channels": [{"channel": 1, "source": "fixed", "value": 199}],
                    },
                },
            ],
            "edges": [
                {"id": "e1", "source": "t1", "target": "r1"},
                {"id": "e2", "source": "r1", "sourceHandle": "midi", "target": "d1"},
            ],
        },
    )
    db_session.add(flow)
    db_session.commit()
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=100, channel=0))
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[18] == 199


async def test_handle_ignores_release_messages(db_session):
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0},
        dmx_device.id,
        222,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_off", note=60, channel=0))
        with pytest.raises(TimeoutError):
            recv.recvfrom(1024)
    finally:
        recv.close()


async def test_handle_ignores_unbound_note(db_session):
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0},
        dmx_device.id,
        222,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        # Note différente de celle liée : ne doit rien envoyer.
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=61, velocity=100, channel=0))
        with pytest.raises(TimeoutError):
            recv.recvfrom(1024)
    finally:
        recv.close()


async def test_handle_scopes_binding_resolution_to_views_displayed_in_a_player(db_session):
    # Bug réel signalé par François le 11/09/2026 (cf. .dev/BUGS.md BUG-013) : deux
    # vues avec la même liaison physique se marchaient dessus, la plus ancienne
    # (id le plus petit) gagnant toujours faute de savoir laquelle est à l'écran.
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view_a = _make_view(db_session, "Vue A")
    view_b = _make_view(db_session, "Vue B")
    binding = {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0}
    # Même binding dans les deux vues, mais des valeurs DMX différentes pour distinguer laquelle a tiré.
    _make_bound_widget_sending_dmx(db_session, view_a.id, binding, dmx_device.id, 111)
    _make_bound_widget_sending_dmx(db_session, view_b.id, binding, dmx_device.id, 222)

    live.set_active_view(object(), view_a.id)  # un Player affiche la vue A, aucun la B
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=100, channel=0))
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[18] == 111  # la vue A est affichée dans un Player, pas la B


async def test_handle_falls_back_to_all_widgets_when_no_player_is_connected(db_session):
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    binding = {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0}
    _make_bound_widget_sending_dmx(db_session, view.id, binding, dmx_device.id, 133)

    assert live.active_view_ids() == set()  # aucun Player connecte
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=100, channel=0))
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[18] == 133


async def test_handle_resolves_the_correct_device_when_two_projects_share_the_same_midi_port(db_session):
    # Bug réel signalé par François le 22/09/2026 (cf. .dev/BUGS.md BUG-041) : le même
    # contrôleur physique enregistré comme Device dans deux projets différents (même
    # port_name) ne déclenchait jamais les widgets du second — `_find_device_by_port`
    # renvoyait toujours le premier Device trouvé, jamais celui réellement porté par
    # le widget de la vue affichée.
    old_project_device = _make_midi_device(db_session, port_name="Fake Port")  # id le plus petit
    new_project_device = _make_midi_device(db_session, port_name="Fake Port")  # même port, autre projet
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session, "Live light (nouveau projet)")
    binding = {"device_id": new_project_device.id, "message": "note", "note": 60, "channel": 0}
    _make_bound_widget_sending_dmx(db_session, view.id, binding, dmx_device.id, 199)

    live.set_active_view(object(), view.id)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=100, channel=0))
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[18] == 199  # le widget lié au second Device (nouveau projet) s'est bien déclenché
    assert old_project_device.id < new_project_device.id  # confirme que l'ordre naturel aurait piégé l'ancien code


# ── MIDI Learn ───────────────────────────────────────────────────────────────


async def test_learn_times_out_without_a_message(db_session, monkeypatch):
    monkeypatch.setattr("packs.midi.transport.start_listening", lambda *a, **k: None)
    device = _make_midi_device(db_session)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    with pytest.raises(asyncio.TimeoutError):
        await midi_dispatch.learn(device, timeout=0.05)

    assert "Fake Port" not in midi_dispatch._learn_waiters  # nettoyé même après un timeout


async def test_learn_resolves_with_the_next_press_and_does_not_dispatch(db_session, monkeypatch):
    monkeypatch.setattr("packs.midi.transport.start_listening", lambda *a, **k: None)
    device = _make_midi_device(db_session)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    learn_task = asyncio.ensure_future(midi_dispatch.learn(device, timeout=2.0))
    await asyncio.sleep(0.01)  # laisser learn() enregistrer son waiter
    midi_dispatch._on_message("Fake Port", mido.Message("note_on", note=42, velocity=90, channel=3))

    result = await learn_task
    assert result == {"device_id": device.id, "message": "note", "note": 42, "channel": 3}


async def test_on_message_bridges_from_a_real_separate_thread(db_session, monkeypatch):
    # `_on_message` est appelé par rtmidi sur SON thread, pas l'event loop — ce
    # test l'appelle depuis un vrai `threading.Thread` (pas juste depuis le
    # thread du test) pour exercer réellement `run_coroutine_threadsafe`.
    import threading

    monkeypatch.setattr("packs.midi.transport.start_listening", lambda *a, **k: None)
    device = _make_midi_device(db_session)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    learn_task = asyncio.ensure_future(midi_dispatch.learn(device, timeout=2.0))
    await asyncio.sleep(0.01)

    thread = threading.Thread(
        target=midi_dispatch._on_message,
        args=("Fake Port", mido.Message("note_on", note=7, velocity=64, channel=0)),
    )
    thread.start()
    thread.join(timeout=2.0)

    result = await learn_task
    assert result == {"device_id": device.id, "message": "note", "note": 7, "channel": 0}


async def test_learn_requires_a_configured_port_name(db_session):
    device = Device(name="Sans port", kind="midi", config={})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    with pytest.raises(ValueError):
        await midi_dispatch.learn(device, timeout=0.05)


# ── Programmer Mode automatique (Launchpad) ─────────────────────────────────


async def test_learn_passes_an_on_ready_hook_that_enters_programmer_mode(db_session, monkeypatch):
    # BUG-016/DEC-31 : un Launchpad retombe en mode Live à chaque rebranchement —
    # `learn()` doit passer un `on_ready` à `start_listening` (pas juste démarrer
    # l'écoute) qui réapplique le mode Programmer dès que le port est (ré)ouvert.
    captured = {}
    monkeypatch.setattr(
        "packs.midi.transport.start_listening",
        lambda port_name, on_message, on_ready=None: captured.update(on_ready=on_ready),
    )
    device = Device(
        name="Launchpad test",
        kind="midi",
        config={"port_name": "Launchpad X LPX MIDI", "hardware_profile": "launchpad_x"},
    )
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    entered = []
    monkeypatch.setattr("packs.midi.led.enter_programmer_mode", lambda port, profile: entered.append((port, profile)))
    monkeypatch.setattr("packs.midi.transport.list_ports", lambda: ["Launchpad X LPX MIDI"])

    learn_task = asyncio.ensure_future(midi_dispatch.learn(device, timeout=2.0))
    await asyncio.sleep(0.01)  # laisser learn() enregistrer son on_ready via start_listening
    assert captured["on_ready"] is not None
    captured["on_ready"]()  # simule ce que fait `outputs.midi` à l'ouverture réelle du port

    midi_dispatch._on_message("Launchpad X LPX MIDI", mido.Message("note_on", note=11, velocity=100, channel=0))
    await learn_task

    assert entered == [("Launchpad X LPX MIDI", "launchpad_x")]


def test_reinitialize_hardware_dispatches_by_hardware_profile(db_session, monkeypatch):
    entered = []
    forgotten = []
    monkeypatch.setattr("packs.midi.led.enter_programmer_mode", lambda port, profile: entered.append((port, profile)))
    monkeypatch.setattr("packs.midi.led.forget_apc_introduction", lambda port: forgotten.append(port))
    monkeypatch.setattr("packs.midi.transport.list_ports", lambda: ["Port Notes", "Port Control"])
    monkeypatch.setattr(midi_dispatch, "_engine", db_session.get_bind())

    launchpad = Device(
        name="Launchpad", kind="midi",
        config={"port_name": "Port Notes", "hardware_profile": "launchpad_x"},
    )
    apc = Device(
        name="APC", kind="midi",
        config={"port_name": "Port Control", "hardware_profile": "apc_mini_mk2"},
    )
    db_session.add(launchpad)
    db_session.add(apc)
    db_session.commit()

    midi_dispatch._reinitialize_hardware("Port Notes")  # Launchpad : Programmer Mode
    midi_dispatch._reinitialize_hardware("Port Control")  # APC : oublie l'Introduction (BUG-018)
    midi_dispatch._reinitialize_hardware("Port inconnu")  # aucun Device : ne doit pas planter

    assert entered == [("Port Notes", "launchpad_x")]
    assert forgotten == ["Port Control"]


# ── Reprise de l'écoute au démarrage (BUG-017) ──────────────────────────────


def test_resume_listening_starts_every_configured_midi_device(db_session, monkeypatch):
    started = []
    monkeypatch.setattr(
        "packs.midi.transport.start_listening",
        lambda port_name, on_message, on_ready=None: started.append(port_name),
    )
    monkeypatch.setattr(midi_dispatch, "_engine", db_session.get_bind())

    db_session.add(Device(name="A", kind="midi", config={"port_name": "Port A"}))
    db_session.add(Device(name="B", kind="midi", config={"port_name": "Port B"}))
    db_session.add(Device(name="Sans port", kind="midi", config={}))
    db_session.add(Device(name="DMX", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0}))
    db_session.commit()

    midi_dispatch.resume_listening()

    assert sorted(started) == ["Port A", "Port B"]


def test_resume_listening_survives_a_device_not_currently_plugged_in(db_session, monkeypatch):
    # Un Device configuré mais débranché au démarrage lève une erreur à
    # l'ouverture du port (mido/rtmidi) — ça ne doit jamais empêcher le
    # serveur de démarrer, ni bloquer les autres Devices.
    def fake_start_listening(port_name, on_message, on_ready=None):
        if port_name == "Débranché":
            raise OSError("unknown port")
        started.append(port_name)

    started = []
    monkeypatch.setattr("packs.midi.transport.start_listening", fake_start_listening)
    monkeypatch.setattr(midi_dispatch, "_engine", db_session.get_bind())

    db_session.add(Device(name="Absent", kind="midi", config={"port_name": "Débranché"}))
    db_session.add(Device(name="Présent", kind="midi", config={"port_name": "Port OK"}))
    db_session.commit()

    midi_dispatch.resume_listening()  # ne doit pas lever

    assert started == ["Port OK"]


# ── Relâchement d'un bouton (MIDI-RELEASE-01) ───────────────────────────────


def test_signature_of_a_note_off_describes_the_same_button_as_the_press():
    # Sans ça, le relâchement ne pourrait jamais retrouver le binding appris sur l'appui.
    press = midi_dispatch._signature(mido.Message("note_on", note=60, velocity=100, channel=0))
    release = midi_dispatch._signature(mido.Message("note_off", note=60, velocity=64, channel=0))
    assert press == release


def _make_flash_widget(session, view_id: int, midi_device_id: int, dmx_device_id: int, note: int = 60) -> Widget:
    """Un pad de flash maintenu : les DEUX déclencheurs sur le même bouton physique, et un bloc
    Condition (`v > 0`, sa valeur par défaut) qui sépare l'appui du relâchement dans le flow."""
    widget = Widget(view_id=view_id, kind="pad")
    session.add(widget)
    session.commit()
    session.refresh(widget)
    signature = {"device_id": midi_device_id, "message": "note", "note": note, "channel": 0}
    session.add(make_binding(widget.id, signature, kind="midi"))
    session.add(make_binding(widget.id, signature, kind="midi_release"))
    session.commit()
    session.add(
        BlockFlow(
            widget_id=widget.id,
            graph_data={
                "nodes": [
                    {"id": "t1", "type": "trigger"},
                    {"id": "c1", "type": "condition", "data": {"expression": "v > 0"}},
                    {
                        "id": "on",
                        "type": "dmx_channels",
                        "data": {"device_id": dmx_device_id, "channels": [{"channel": 1, "source": "fixed", "value": 255}]},
                    },
                    {
                        "id": "off",
                        "type": "dmx_channels",
                        "data": {"device_id": dmx_device_id, "channels": [{"channel": 1, "source": "fixed", "value": 0}]},
                    },
                ],
                "edges": [
                    {"id": "e1", "source": "t1", "target": "c1"},
                    {"id": "e2", "source": "c1", "sourceHandle": "true", "target": "on"},
                    {"id": "e3", "source": "c1", "sourceHandle": "false", "target": "off"},
                ],
            },
        )
    )
    session.commit()
    return widget


async def test_release_triggers_the_widget_with_v_zero_so_a_flash_gives_the_light_back(db_session):
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    _make_flash_widget(db_session, view.id, midi_device.id, dmx_device.id)
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_on", note=60, velocity=127, channel=0))
        pressed, _ = recv.recvfrom(1024)
        await midi_dispatch._handle("Fake Port", mido.Message("note_off", note=60, velocity=64, channel=0))
        released, _ = recv.recvfrom(1024)
    finally:
        recv.close()

    assert pressed[18] == 255  # doigt posé : à fond
    assert released[18] == 0  # doigt levé : la lumière est rendue


async def test_release_does_nothing_for_a_widget_without_a_release_binding(db_session):
    # Le comportement d'avant MIDI-RELEASE-01, qui reste celui de tous les widgets ordinaires :
    # lever le doigt ne déclenche rien.
    midi_device = _make_midi_device(db_session)
    dmx_device = _make_dmx_device(db_session)
    view = _make_view(db_session)
    _make_bound_widget_sending_dmx(
        db_session,
        view.id,
        {"device_id": midi_device.id, "message": "note", "note": 60, "channel": 0},
        dmx_device.id,
        222,
    )
    midi_dispatch.configure(asyncio.get_running_loop(), engine=db_session.get_bind())

    recv = _listen_artnet()
    try:
        await midi_dispatch._handle("Fake Port", mido.Message("note_off", note=60, velocity=0, channel=0))
        with pytest.raises(TimeoutError):
            recv.recvfrom(1024)
    finally:
        recv.close()
