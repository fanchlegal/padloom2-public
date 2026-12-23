"""La vérification avant spectacle : elle trouve ce qui manque, se tait quand tout va bien, n'envoie rien."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from models import BlockFlow, Device, Project, View, Widget
from packs.audio import engine as audio_engine, files as audio_files
from packs.dmx import transport as dmx
from packs.midi import transport as midi
from packs.verification import check
from tests.factories import add_bound_widget, make_fixture, make_scene, make_sequence


@pytest.fixture(autouse=True)
def _hardware(monkeypatch, tmp_path):
    monkeypatch.setattr(midi, "list_device_ports", lambda: ["APC mini Out"])
    monkeypatch.setattr(dmx, "list_serial_ports", lambda: ["/dev/cu.usb1"])
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(audio_engine, "check_output", lambda: "Haut-parleurs")


def _save(session, *rows):
    session.add_all(rows)
    session.commit()
    return rows[0].id


def _pad(session, view_id: int, *blocks: tuple[str, dict], linked: bool = True, **extra) -> Widget:
    """Un pad dont les blocs s'enchaînent derrière le déclencheur."""
    widget = add_bound_widget(session, view_id, style=extra.pop("style", {"label": "Go"}), local_no=1, **extra)
    nodes = [{"id": "0", "type": "trigger", "data": {}}]
    nodes += [{"id": str(i), "type": t, "data": c} for i, (t, c) in enumerate(blocks, 1)]
    edges = [{"source": str(i), "target": str(i + 1)} for i in range(len(blocks))] if linked else []
    _save(session, BlockFlow(widget_id=widget.id, graph_data={"nodes": nodes, "edges": edges}))
    return widget


def _texts(session, project_id: int = 1) -> list[str]:
    return [p["texte"] for p in check.run(session, project_id).problems]


def test_missing_file_deleted_object_and_empty_choice_say_where(db_session, tmp_path):
    sf.write(tmp_path / "pluie.mp3", np.zeros(8000), 8000)
    view = _save(db_session, View(name="Régie", project_id=1))
    pad = _pad(
        db_session, view,
        ("audio_output", {"file": "pluie.mp3"}),
        ("audio_output", {"file": "orage.mp3"}),
        ("audio_output", {"file": ""}),
        ("recall_scene", {"scene_id": 99}),
        ("recall_scene", {}),
        ("recall_scene_up_down", {"scene_id": 99}),
        ("bloc_disparu", {}),
    )
    report = check.run(db_session, 1)
    assert [p["texte"] for p in report.problems] == [
        "Lecture audio : le fichier « orage.mp3 » est introuvable",
        "Lecture audio : « Fichier » n'est pas choisi",
        "Rappeler une mémoire : « Mémoire » désigne un objet supprimé",
        "Rappeler une mémoire : « Mémoire » n'est pas choisi",
        "Rappeler une mémoire (montée et descente) : « Mémoire » désigne un objet supprimé",
        "Le bloc « bloc_disparu » n'existe pas sur cet ordinateur, ou ne se charge pas",
    ]
    assert {(p["lieu"], p["lien"]) for p in report.problems} == {("Vue « Régie » → Go (#1)", f"/widgets/{pad.id}/blocks")}
    assert "Fichiers présents : 1" in report.oks


def test_a_healthy_project_has_nothing_to_report(db_session, tmp_path):
    sf.write(tmp_path / "pluie.mp3", np.zeros(8000), 8000)
    dmx_id = _save(db_session, Device(name="Face", kind="dmx_usb", config={"port": "/dev/cu.usb1"}, project_id=1))
    # « In » enregistré, « Out » listé : le même appareil (macOS).
    midi_id = _save(db_session, Device(name="APC", kind="midi", config={"port_name": "APC mini In"}, project_id=1))
    lamp = _save(db_session, make_fixture("PAR", dmx_id, 1))
    scene = _save(db_session, make_scene("Nuit", [{"device_id": dmx_id, "channel": 1, "value": 9}]))
    view = _save(db_session, View(name="Régie", project_id=1))
    _pad(
        db_session, view,
        ("recall_scene", {"scene_id": str(scene)}),  # un numéro gardé en texte vaut le nombre
        ("dmx_roles", {"fixture_ids": []}),  # vide = la sélection en cours
        ("select_fixture", {"fixture_ids": []}),
        ("dmx_channels", {"device_id": dmx_id}),
        ("audio_output", {"file": "pluie.mp3", "channel": "jamais vu"}),
        ("switch_view", {"target_view_id": view}),
        binding={"device_id": midi_id, "note": 1},
        style={"label": "Go", "fixture_id": 99},  # reste d'une ancienne version
    )
    _save(db_session, Widget(view_id=view, kind="light", local_no=2, style={"fixture_id": lamp}))
    _save(db_session, Widget(view_id=view, kind="audioplayer", local_no=3, style={"source_widget_id": None}))
    report = check.run(db_session, 1)
    assert report.problems == [] and report.unknowns == []
    assert "La sortie son s'ouvre (Haut-parleurs)" in report.oks


def test_a_block_without_a_wire_never_runs_so_it_is_not_reported(db_session):
    view = _save(db_session, View(name="Régie", project_id=1))
    _pad(db_session, view, ("recall_scene", {}), linked=False)
    assert _texts(db_session) == []


def test_a_number_given_again_to_another_kind_of_device_is_not_a_match(db_session):
    midi_id = _save(db_session, Device(name="APC", kind="midi", config={"port_name": "APC mini Out"}, project_id=1))
    view = _save(db_session, View(name="Régie", project_id=1))
    _pad(db_session, view, ("dmx_channels", {"device_id": midi_id}))
    assert _texts(db_session) == ["Régler des canaux DMX : « Device » désigne un objet supprimé"]


def test_sequences_fixtures_bindings_and_cue_lists_are_checked_too(db_session):
    view = _save(db_session, View(name="Régie", project_id=1))
    _save(db_session, make_fixture("PAR", 77, 1))
    _save(db_session, make_sequence("Orage", [{"id": "t"}], [{"id": "b", "type": "recall_scene", "config": {"scene_id": 99}}]))
    add_bound_widget(db_session, view, {"device_id": 78}, style={"label": "Noir"}, local_no=2)
    cues = {"label": "Conduite", "passages": [
        {"pad": 2, "text": "ok"}, {"pad": None, "text": "Entracte"}, {"pad": 9, "text": "Final"},
    ], "touches": [{"name": "F1", "pad": None}]}
    _save(db_session, Widget(view_id=view, kind="conduite", local_no=3, style=cues))
    _save(db_session, Widget(view_id=view, kind="light", local_no=4, style={"fixture_id": 99}))
    found = {(p["texte"], p["lieu"]) for p in check.run(db_session, 1).problems}
    assert found == {
        ("Utilise un objet supprimé (Périphérique)", "Projecteurs → PAR"),
        ("Rappeler une mémoire : « Mémoire » désigne un objet supprimé", "Séquences → Orage"),
        ("Utilise un objet supprimé (Périphérique)", "Vue « Régie » → Noir (#2)"),
        ("Utilise un objet supprimé (Projecteurs)", "Vue « Régie » → light (#4)"),
        ("Le passage « Final » vise un pad supprimé (#9)", "Vue « Régie » → Conduite (#3)"),
        ("La touche « F1 » ne lance aucun pad", "Vue « Régie » → Conduite (#3)"),
    }


def test_unplugged_ports_are_problems_and_silent_devices_are_only_unknown(db_session, monkeypatch):
    _save(
        db_session,
        Device(name="APC", kind="midi", config={"port_name": "Launchpad"}, project_id=1),
        Device(name="Boîtier", kind="dmx_usb", config={}, project_id=1),
        Device(name="Réseau", kind="dmx_artnet", config={"host": "10.0.0.9"}, project_id=1),
        Device(name="Vidéo", kind="osc", config={"host": "10.0.0.8", "port": 9000}, project_id=1),
    )
    report = check.run(db_session, 1)
    assert [p["texte"] for p in report.problems] == [
        "Contrôleur MIDI : « Launchpad » n'est pas branché",
        "Interface DMX USB : aucun port n'est choisi",
    ]
    assert [u["texte"] for u in report.unknowns] == ["Univers DMX Art-Net", "Cible OSC"]


def test_no_sound_output_matters_only_to_a_project_with_sound(db_session, monkeypatch):
    def gone():
        raise RuntimeError("Internal PortAudio error")

    monkeypatch.setattr(audio_engine, "check_output", gone)
    assert _texts(db_session) == []
    _save(db_session, View(name="Régie", project_id=1, init_script="await pl.audio.play('a.mp3')"))
    [text] = _texts(db_session)
    assert text.startswith("La sortie son ne s'ouvre pas")


def test_the_output_is_really_opened_unless_a_sound_is_playing(monkeypatch):
    monkeypatch.undo()  # la vraie `check_output`, sur une fausse carte son
    opened = []
    fake = SimpleNamespace(
        query_devices=lambda device, kind: {"name": "Carte"},
        check_output_settings=lambda device: opened.append(device),
    )
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    monkeypatch.setattr(audio_engine, "_channels", {"principal": None})
    monkeypatch.setattr(audio_engine.sortie, "index", lambda: 3)
    monkeypatch.setattr(audio_engine, "status", lambda channel: "stopped")
    assert audio_engine.check_output() == "Carte" and opened == [3]
    monkeypatch.setattr(audio_engine, "status", lambda channel: "playing")
    assert audio_engine.check_output() == "Carte" and opened == [3]


def test_other_projects_and_templates_are_left_out(db_session):
    _save(db_session, Project(id=2, name="Autre"))
    other = _save(db_session, View(name="Ailleurs", project_id=2))
    model = _save(db_session, View(name="Modèle", is_template=True))
    _pad(db_session, other, ("recall_scene", {}))
    _pad(db_session, model, ("recall_scene", {}))
    assert _texts(db_session) == []
    assert len(_texts(db_session, 2)) == 1


def test_route_works_while_locked_and_refuses_an_unknown_project(client):
    from packs.verrou import guard

    guard._locked = True
    try:
        answer = client.get("/api/verification/1")
    finally:
        guard._locked = False
    assert answer.status_code == 200 and answer.json()["problemes"] == []
    assert client.get("/api/verification/999").status_code == 404
