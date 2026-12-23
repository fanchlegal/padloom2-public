import mido
from sqlmodel import select

from packs.dmx import state as console_state
from packs.midi import led as led_feedback
import extensions
import live
from models import BlockFlow, Device, Widget
from packs.dmx import api as dmx_api
from packs.dmx import entities as domain_entities
from factories import add_bound_widget, make_fixture
from packs.dmx import transport as dmx
from packs.midi import transport as midi


class _FakePort:
    closed = False

    def __init__(self, sent: list):
        self._sent = sent

    def send(self, message):
        self._sent.append(message)


def _fake_open_output(sent: list):
    return lambda name: _FakePort(sent)


def setup_function():
    midi._ports.clear()
    dmx._buffers.clear()
    led_feedback._apc_introduced_ports.clear()
    led_feedback._lit.clear()  # ce qui est allumé sur une surface, cf. BUG-057
    console_state._selected_fixture_ids.clear()
    live._connection_views.clear()


# ── Fonctions pures ─────────────────────────────────────────────────────────


def test_fixture_color_from_rgb_roles(db_session):
    device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    fixture = make_fixture(
        name="Proj", device_id=device.id, base_channel=10, roles={"red": 0, "green": 1, "blue": 2}
    )
    dmx.set_channels(device.id, {10: 200, 11: 50, 12: 10})

    assert dmx_api.fixture_color(domain_entities.Fixture.of(fixture)) == (200, 50, 10)


def test_fixture_color_from_dimmer_role_is_grayscale(db_session):
    device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    fixture = make_fixture(name="Proj", device_id=device.id, base_channel=5, roles={"dimmer": 0})
    dmx.set_channels(device.id, {5: 128})

    assert dmx_api.fixture_color(domain_entities.Fixture.of(fixture)) == (128, 128, 128)


def test_fixture_color_follows_the_dimmer_and_the_white_channel(db_session):
    """Même couleur que le widget à l'écran (BUG-148)."""
    device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    fixture = domain_entities.Fixture.of(make_fixture(
        name="PAR", device_id=device.id, base_channel=1,
        roles={"dimmer": 0, "red": 1, "green": 2, "blue": 3, "white": 4},
    ))
    for sent, expected in (
        ({1: 0, 2: 0, 3: 0, 4: 255, 5: 0}, (0, 0, 0)),  # gradateur fermé : rien ne sort
        ({1: 51}, (0, 0, 51)),
        ({1: 255, 4: 0, 5: 200}, (200, 200, 200)),  # blanc seul
        ({4: 255, 5: 255}, (128, 128, 255)),  # le mélange ne dépasse jamais 255
    ):
        dmx.set_channels(device.id, sent)
        assert dmx_api.fixture_color(fixture) == expected


def test_resolve_output_port_apc_mini_looks_for_control(monkeypatch):
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])
    assert led_feedback.resolve_output_port("APC mini mk2 Notes", "apc_mini_mk2") == "APC mini mk2 Control"


def test_resolve_output_port_exact_match(monkeypatch):
    monkeypatch.setattr(midi, "list_ports", lambda: ["Some Port"])
    assert led_feedback.resolve_output_port("Some Port", None) == "Some Port"


def test_resolve_output_port_suffix_swap(monkeypatch):
    monkeypatch.setattr(midi, "list_ports", lambda: ["Launchpad X LPX MIDI In"])
    assert led_feedback.resolve_output_port("Launchpad X LPX MIDI Out", "launchpad_x") == "Launchpad X LPX MIDI In"


def test_resolve_output_port_returns_none_when_nothing_matches(monkeypatch):
    monkeypatch.setattr(midi, "list_ports", lambda: ["Totally Unrelated"])
    assert led_feedback.resolve_output_port("Missing Port", None) is None


def test_apc_rgb_sysex_splits_8bit_components_into_7bit_pairs():
    data = led_feedback._apc_rgb_sysex(5, 255, 128, 1)
    assert data[6] == 5 and data[7] == 5  # startPad == endPad
    assert data[8] == 1 and data[9] == 0x7F  # 255 = 0b1_1111111
    assert data[10] == 1 and data[11] == 0  # 128 = 0b1_0000000
    assert data[12] == 0 and data[13] == 1  # 1 = 0b0_0000001


def test_palette_velocity_maps_pure_red_and_off():
    assert led_feedback._palette_velocity(0, 0, 0) == 0
    assert led_feedback._palette_velocity(200, 10, 10) == 69


def test_palette_velocity_keeps_the_hue_of_a_weak_colour():
    """Un rouge à 30 % reste rouge, un bleu aussi ; un gris reste blanc (BUG-148)."""
    assert led_feedback._palette_velocity(76, 0, 0) == 69
    assert led_feedback._palette_velocity(0, 0, 76) == 41
    assert led_feedback._palette_velocity(0, 0, 255) == 41
    assert led_feedback._palette_velocity(76, 76, 76) == 3


# ── Envoi LED réel (mido mocké, comme test_outputs_midi.py) ─────────────────


def test_send_led_apc_mini_sends_introduction_once_then_rgb_sysex_within_grid_range(monkeypatch):
    # BUG-018 : le protocole officiel Akai exige un message "Introduction" avant
    # tout autre SysEx spécifique au device, sans quoi le firmware n'applique
    # jamais la couleur — jamais envoyé jusqu'ici (repris de padloom v1 par
    # DEC-11 sans ce handshake). Envoyé une seule fois par port (pas à chaque
    # couleur) : le renvoyer à chaque appel a fait échouer silencieusement la
    # 2e mise à jour en conditions réelles, vraisemblablement un problème de
    # cadence SysEx.
    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.send_led("APC mini mk2 Control", "apc_mini_mk2", 0x10, 255, 0, 0)
    assert len(sent) == 2
    assert sent[0].type == "sysex"
    assert sent[0].data == tuple(led_feedback._apc_introduction_sysex())
    assert sent[1].type == "sysex"

    sent.clear()
    led_feedback.send_led("APC mini mk2 Control", "apc_mini_mk2", 0x11, 0, 255, 0)  # 2e pad, même port
    assert len(sent) == 1  # pas de ré-introduction, juste la couleur
    assert sent[0].type == "sysex"
    assert sent[0].data[6] == 0x11


def test_send_led_apc_mini_track_and_scene_buttons_are_single_led_fixed_color(monkeypatch):
    # BUG-023 : Track (0x64-0x6B) et Scene Launch (0x70-0x77) ne sont PAS des
    # LEDs RGB sur l'APC mini mk2 (protocole officiel : "Single LED Behavior/
    # Color") — juste allumé/éteint, dans une couleur fixée par le matériel
    # (rouge pour Track, vert pour Scene, jamais la teinte demandée).
    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.send_led("APC mini mk2 Control", "apc_mini_mk2", 0x64, 245, 158, 11)  # Track 1, ambre demandé
    assert len(sent) == 1
    assert sent[0].type == "note_on"
    assert sent[0].note == 0x64
    assert sent[0].velocity == 1  # allumé, peu importe la teinte demandée

    sent.clear()
    led_feedback.send_led("APC mini mk2 Control", "apc_mini_mk2", 0x77, 0, 0, 0)  # Scene 8, couleur "éteinte"
    assert sent == [mido.Message("note_on", note=0x77, velocity=0, channel=0)]


def test_send_led_apc_mini_shift_has_no_led_at_all(monkeypatch):
    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.send_led("APC mini mk2 Control", "apc_mini_mk2", 0x7A, 255, 0, 0)

    assert sent == []  # protocole officiel : "LED: None" — rien à envoyer


def test_send_led_launchpad_x_sends_programmer_mode_then_rgb(monkeypatch):
    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.send_led("Launchpad X LPX MIDI In", "launchpad_x", 11, 255, 128, 0)

    assert len(sent) == 2
    assert sent[0].data == tuple(led_feedback._PROGRAMMER_MODE_SYSEX["launchpad_x"])
    assert sent[1].data[7] == 11  # note
    assert sent[1].data[8] == 255 >> 1


def test_send_led_generic_device_sends_note_on_with_palette_velocity(monkeypatch):
    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.send_led("Some MIDI Device", None, 42, 200, 10, 10)

    assert len(sent) == 1
    assert sent[0].type == "note_on"
    assert sent[0].note == 42
    assert sent[0].velocity == 69


# ── retour LED après un envoi DMX (bout en bout, à travers les deux packs) ──────
#
# Le pack DMX calcule une couleur depuis SES projecteurs et la passe au noyau
# (`extensions.led_set`) ; le pack MIDI, enregistré comme puits, l'allume. Aucun des deux
# n'importe l'autre (cf. DEC-81) — ces tests vérifient la chaîne complète.


def _make_bound_widget(session, fixture_id: int, midi_device_id: int, note: int) -> Widget:
    widget = add_bound_widget(
        session,
        _make_view(session).id,
        {"device_id": midi_device_id, "message": "note", "note": note, "channel": 0},
        style={"fixture_id": fixture_id},
    )
    session.add(BlockFlow(widget_id=widget.id, graph_data={"nodes": [], "edges": []}))
    session.commit()
    return widget


def _make_view(session):
    from models import View

    view = View(name="V")
    session.add(view)
    session.commit()
    session.refresh(view)
    return view


def test_dmx_write_pushes_led_color_to_the_bound_widget(db_session, monkeypatch):
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)

    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"red": 0, "green": 1, "blue": 2})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)

    _make_bound_widget(db_session, fixture.id, midi_device.id, note=5)

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    dmx.set_channels(dmx_device.id, {1: 255, 2: 0, 3: 0})
    dmx_api._push_led_colors(db_session, dmx_device.id, {1: 255, 2: 0, 3: 0})

    assert len(sent) == 2  # introduction (BUG-018) + couleur
    assert sent[1].type == "sysex"
    assert sent[1].data[6] == 5  # note liée


def test_dmx_write_noop_when_channels_written_are_unrelated_to_any_fixture(db_session, monkeypatch):
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes"})
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)

    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"red": 0})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)
    _make_bound_widget(db_session, fixture.id, midi_device.id, note=5)

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    # Canal 50 n'appartient pas à la fixture (qui n'utilise que le canal 1) : rien à faire.
    dmx_api._push_led_colors(db_session, dmx_device.id, {50: 10})

    assert sent == []


def test_dmx_write_noop_when_no_widget_is_bound(db_session, monkeypatch):
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    db_session.add(dmx_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"red": 0})
    db_session.add(fixture)
    db_session.commit()

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    dmx_api._push_led_colors(db_session, dmx_device.id, {1: 255})

    assert sent == []


def test_dmx_write_noop_when_the_widget_does_not_follow_a_fixture(db_session, monkeypatch):
    # Seul `style.fixture_id` relie un widget à un projecteur ; sans lui, rien à allumer.
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes"})
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)

    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"red": 0})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)

    # style sans fixture_id : le retour LED ne doit rien envoyer
    add_bound_widget(
        db_session,
        _make_view(db_session).id,
        {"device_id": midi_device.id, "message": "note", "note": 5, "channel": 0},
        style={},
    )

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    dmx_api._push_led_colors(db_session, dmx_device.id, {1: 255})

    assert sent == []


# ── resync_view_leds (BUG-019/DEC-33) ───────────────────────────────────────


def test_view_shown_pushes_the_live_fixture_color_over_the_configured_one(db_session, monkeypatch):
    """À l'affichage d'une vue, le pack DMX repousse la couleur COURANTE de ses projecteurs,
    par-dessus la couleur configurée que le pack MIDI vient de poser (BUG-019). Les deux packs
    s'enchaînent par le hook `view_shown` du noyau, sans se connaître (DEC-81)."""
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)

    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"red": 0, "green": 1, "blue": 2})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)

    widget = _make_bound_widget(db_session, fixture.id, midi_device.id, note=5)
    widget.style = {**widget.style, "color": "#000000"}  # ne doit pas servir : la fixture est réellement pilotée
    db_session.add(widget)
    db_session.commit()

    dmx.set_channels(dmx_device.id, {1: 10, 2: 20, 3: 30})

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    extensions.emit("view_shown", db_session, widget.view_id)

    # Le pack MIDI pose d'abord la couleur configurée (#000000), le pack DMX la couleur
    # courante du projecteur par-dessus : c'est le dernier envoi qui compte.
    leds = [m for m in sent if m.type == "sysex" and len(m.data) > 9]
    assert leds[-1].data[6] == 5  # note liée
    # RGB (10,20,30) encodé en paires MSB/LSB 7 bits (cf. _apc_rgb_sysex) : rouge = 10
    assert leds[-1].data[8:10] == (0, 10)


def test_resync_view_leds_falls_back_to_style_color_when_fixture_is_off(db_session, monkeypatch):
    # BUG-019 : un widget purement décoratif (couleur fixe, jamais piloté par un
    # vrai dmx_roles — cf. la vue "AKAI") a une Fixture dont les canaux
    # restent à 0 après un redémarrage. Sans repli, sa LED s'éteindrait au lieu
    # de refléter la couleur configurée.
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)

    fixture = make_fixture(name="Indicateur", device_id=dmx_device.id, base_channel=1, roles={"red": 0, "green": 1, "blue": 2})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)

    widget = _make_bound_widget(db_session, fixture.id, midi_device.id, note=7)
    widget.style = {**widget.style, "color": "#22c55e"}
    db_session.add(widget)
    db_session.commit()

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    led_feedback.resync_view_leds(db_session, widget.view_id)

    assert len(sent) == 2
    assert sent[1].data[6] == 7
    assert sent[1].data[8:10] == (0, 0x22)  # rouge = 0x22 (34), MSB=0


def test_resync_view_leds_skips_widgets_without_note_binding_or_color(db_session, monkeypatch):
    view = _make_view(db_session)
    add_bound_widget(db_session, view.id, None, style={})
    add_bound_widget(
        db_session, view.id,
        {"device_id": 999, "message": "control_change", "controller": 1, "channel": 0},
    )

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))

    led_feedback.resync_view_leds(db_session, view.id)  # ne doit pas planter

    assert sent == []


def test_resync_view_leds_sends_apc_grid_in_a_single_bulk_sysex(db_session, monkeypatch):
    # BUG-026 : un message SysEx par pad se voyait à l'écran (allumage visible
    # pad par pad, lent) — le protocole officiel permet de regrouper toute la
    # grille dans un seul message.
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(midi_device)

    view = _make_view(db_session)
    notes_and_colors = [(0, "#ff0000"), (1, "#00ff00"), (2, "#0000ff")]
    for note, color in notes_and_colors:
        add_bound_widget(
            db_session, view.id,
            {"device_id": midi_device.id, "message": "note", "note": note, "channel": 0},
            style={"color": color},
        )

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    led_feedback.resync_view_leds(db_session, view.id)

    # 1 Introduction + 1 SEUL SysEx pour les 3 pads (pas 3 messages couleur séparés)
    assert len(sent) == 2
    assert sent[0].data == tuple(led_feedback._apc_introduction_sysex())
    bulk = sent[1]
    assert bulk.type == "sysex"
    # 3 blocs de 8 octets (startPad endPad R G B) après l'en-tête de 6 octets
    assert len(bulk.data) == 6 + 3 * 8
    notes_in_message = [bulk.data[6 + i * 8] for i in range(3)]
    assert notes_in_message == [0, 1, 2]


def test_resync_view_leds_chunks_large_grids_across_several_bulk_sysex(db_session, monkeypatch):
    # BUG-027 : un seul SysEx pour les 64 pads de la vue AKAI n'en mettait à
    # jour que la moitié en conditions réelles (buffer SysEx du firmware
    # probablement trop petit pour un message aussi long) — les pads sont
    # désormais répartis en paquets de `_APC_BULK_CHUNK_SIZE`.
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(midi_device)

    view = _make_view(db_session)
    for note in range(0x00, 0x28):  # 40 pads : > 2 paquets de 16
        add_bound_widget(
            db_session, view.id,
            {"device_id": midi_device.id, "message": "note", "note": note, "channel": 0},
            style={"color": "#ff0000"},
        )

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    led_feedback.resync_view_leds(db_session, view.id)

    bulk_messages = sent[1:]  # sent[0] = introduction
    assert len(bulk_messages) == 3  # ceil(40 / 16)
    sizes = [len(m.data) - 6 for m in bulk_messages]  # octets de données hors en-tête, par bloc de 8
    assert sizes == [16 * 8, 16 * 8, 8 * 8]
    all_notes = [m.data[6 + i * 8] for m in bulk_messages for i in range((len(m.data) - 6) // 8)]
    assert all_notes == list(range(0x00, 0x28))


def test_resync_launchpad_groups_leds_in_one_sysex_including_top_row(db_session, monkeypatch):
    """BUG-036 : un seul SysEx (pas un par pad), et la rangée du haut (CC 91) s'allume aussi."""
    sent: list = []
    monkeypatch.setattr(midi, "list_ports", lambda: ["Launchpad X LPX MIDI In"])
    monkeypatch.setattr(midi, "send", lambda port, msg: sent.append(msg))
    device = Device(
        name="LX", kind="midi",
        config={"port_name": "Launchpad X LPX MIDI Out", "hardware_profile": "launchpad_x"},
    )
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    view = _make_view(db_session)
    for binding in ({"message": "note", "note": 11}, {"message": "control_change", "controller": 91}):
        add_bound_widget(
            db_session, view.id, {"device_id": device.id, "channel": 0, **binding},
            style={"color": "#ff0000"},
            local_no=len(db_session.exec(select(Widget)).all()) + 1,
        )

    led_feedback.resync_view_leds(db_session, view.id)

    leds = [m for m in sent if m.data[5:6] == (0x03,)]
    assert len(leds) == 1
    assert leds[0].data[6:] == (0x03, 11, 127, 0, 0, 0x03, 91, 127, 0, 0)




# ── LED « simple » (Track/Scene de l'APC) : éteinte dès que la couleur est sombre ──


def test_single_led_is_off_for_dark_colours_not_only_pure_black():
    # Le champ `color` est à la fois l'apparence écran et le retour LED : exiger le noir exact
    # obligeait à poser un pad invisible à l'écran. Un gris très sombre éteint maintenant la LED
    # tout en restant lisible.
    assert led_feedback._is_dark(0x00, 0x00, 0x00) is True
    assert led_feedback._is_dark(0x1A, 0x1A, 0x1A) is True   # #1a1a1a : visible, LED éteinte
    assert led_feedback._is_dark(0x6B, 0x72, 0x80) is False  # gris moyen : allumée
    assert led_feedback._is_dark(0xEF, 0x44, 0x44) is False  # rouge vif : allumée
    assert led_feedback._is_dark(0x00, 0x66, 0x00) is False  # vert franc : allumée


def test_changing_view_turns_off_what_the_previous_one_had_lit(db_session, monkeypatch):
    """BUG-057 : une touche allumée par la vue d'avant, et sans widget dans celle-ci, restait
    allumée sur le contrôleur — on y voyait un mélange des deux vues."""
    sent: list = []
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Control"])
    monkeypatch.setattr(midi, "send", lambda port, msg: sent.append(msg))
    device = Device(
        name="APC", kind="midi",
        config={"port_name": "APC mini mk2 Control", "hardware_profile": "apc_mini_mk2"},
    )
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    first, second = _make_view(db_session), _make_view(db_session)
    signature = {"device_id": device.id, "channel": 0, "message": "note"}
    # La vue 1 allume les pads 5 (grille) et 112 (colonne Scene) ; la vue 2 n'utilise que le 5.
    for view, notes in ((first, (5, 112)), (second, (5,))):
        for note in notes:
            add_bound_widget(
                db_session, view.id, {**signature, "note": note}, style={"color": "#ff0000"},
                local_no=len(db_session.exec(select(Widget)).all()) + 1,
            )

    led_feedback.resync_view_leds(db_session, first.id)
    sent.clear()
    led_feedback.resync_view_leds(db_session, second.id)

    # Le pad 112 (LED simple) doit avoir reçu son extinction explicite.
    assert any(m.type == "note_on" and m.note == 112 and m.velocity == 0 for m in sent)
    # Et le pad 5, toujours utilisé, reste allumé — pas éteint au passage.
    assert not any(m.type == "note_on" and m.note == 5 and m.velocity == 0 for m in sent)


# ── Poussée en masse (extensions.led_set_many) ──────────────────────────────


def test_set_widget_colors_sends_one_bulk_sysex_for_the_whole_grid(db_session, monkeypatch):
    # WIDGET-SPECTRUM-01 : animer des pads (un spectre sonore) repeint des dizaines de widgets
    # par image. Un `set_widget_color` par pad = un SysEx par pad, ce que BUG-026/BUG-027
    # interdisent — le puits en masse doit les regrouper comme le fait `resync_view_leds`.
    midi_device = Device(
        name="APC", kind="midi", config={"port_name": "APC mini mk2 Notes", "hardware_profile": "apc_mini_mk2"}
    )
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(midi_device)

    view = _make_view(db_session)
    widgets = [
        add_bound_widget(
            db_session, view.id,
            {"device_id": midi_device.id, "message": "note", "note": note, "channel": 0},
            kind="spectrumcell",
        )
        for note in (0, 1, 2)
    ]

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Notes", "APC mini mk2 Control"])

    led_feedback.set_widget_colors(db_session, [(w.id, (255, 0, 0)) for w in widgets])

    assert len(sent) == 2  # Introduction + UN message pour les 3 pads
    assert len(sent[1].data) == 6 + 3 * 8
    assert [sent[1].data[6 + i * 8] for i in range(3)] == [0, 1, 2]


def test_set_widget_colors_ignores_a_widget_without_a_midi_trigger(db_session, monkeypatch):
    view = _make_view(db_session)
    unbound = add_bound_widget(db_session, view.id, None, kind="spectrumcell")

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["APC mini mk2 Control"])

    led_feedback.set_widget_colors(db_session, [(unbound.id, (255, 0, 0))])

    assert sent == []


def test_led_set_many_reaches_the_registered_bulk_sink(db_session):
    # Le noyau est un passe-plat : il transmet la liste entière, il ne boucle pas.
    calls: list = []
    extensions.register_led_bulk_sink(lambda session, entries: calls.append(entries))
    try:
        extensions.led_set_many(db_session, [(1, (255, 0, 0)), (2, (0, 255, 0))])
        assert calls == [[(1, (255, 0, 0)), (2, (0, 255, 0))]]
        extensions.led_set_many(db_session, [])  # rien à pousser : pas d'appel du tout
        assert len(calls) == 1
    finally:
        extensions.register_led_bulk_sink(led_feedback.set_widget_colors)


# ── Seule la vue affichée tient la surface (BUG-147) ────────────────────────


def test_a_widget_of_a_view_that_is_not_shown_does_not_touch_the_surface(db_session, monkeypatch):
    midi_device = Device(name="Pads", kind="midi", config={"port_name": "Pads"})
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(midi_device)
    widget = _make_bound_widget(db_session, 0, midi_device.id, note=5)
    other = _make_view(db_session)

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["Pads"])

    live.set_active_view(object(), other.id)
    extensions.led_set(db_session, widget.id, (0, 255, 0))
    extensions.led_set_many(db_session, [(widget.id, (0, 255, 0))])
    assert sent == []

    live.set_active_view(object(), widget.view_id)  # affichée sur un second Player
    extensions.led_set(db_session, widget.id, (0, 255, 0))
    assert [m.note for m in sent] == [5]


def test_a_dark_fixture_turns_off_the_button_lit_by_the_previous_view(db_session, monkeypatch):
    dmx_device = Device(name="Univers", kind="dmx_artnet", config={"host": "127.0.0.1"})
    midi_device = Device(name="Pads", kind="midi", config={"port_name": "Pads"})
    db_session.add(dmx_device)
    db_session.add(midi_device)
    db_session.commit()
    db_session.refresh(dmx_device)
    db_session.refresh(midi_device)
    fixture = make_fixture(name="Proj", device_id=dmx_device.id, base_channel=1, roles={"dimmer": 0})
    db_session.add(fixture)
    db_session.commit()
    db_session.refresh(fixture)
    widget = _make_bound_widget(db_session, fixture.id, midi_device.id, note=5)

    sent: list = []
    monkeypatch.setattr(mido, "open_output", _fake_open_output(sent))
    monkeypatch.setattr(midi, "list_ports", lambda: ["Pads"])

    extensions.emit("view_shown", db_session, widget.view_id)

    assert [(m.note, m.velocity) for m in sent if m.type == "note_on"] == [(5, 0)]
