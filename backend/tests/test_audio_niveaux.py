"""Égaliser le volume des sons : la mesure, le plafond, et une correction acceptée puis retirée (DEC-186)."""

import asyncio
import io
import time

import numpy as np
import pytest
import soundfile as sf
from sqlmodel import Session, select

from models import BlockFlow, Entity, Project, View, Widget
from packs.audio import corrections, engine as audio, files as audio_files, loudness
from packs.verrou import guard

RATE = 48000


def _sine(level_db: float, seconds: float = 2.0, sides: int = 2) -> np.ndarray:
    wave = 10 ** (level_db / 20) * np.sin(2 * np.pi * 1000 * np.arange(int(RATE * seconds)) / RATE)
    return np.stack([wave] * sides, axis=1)


def _measure(tmp_path, data: np.ndarray, rate: int = RATE) -> loudness.Loudness:
    sf.write(tmp_path / "mesure.wav", data, rate, subtype="FLOAT")
    return loudness.measure(str(tmp_path / "mesure.wav"))


# --- la mesure ----------------------------------------------------------------------


def test_les_valeurs_de_reference_de_la_norme(tmp_path):
    # EBU Tech 3341, cas 1 : 1 kHz stéréo à -23 dBFS se lit -23 LUFS, à 0,1 près.
    assert _measure(tmp_path, _sine(-23)).lufs == pytest.approx(-23, abs=0.1)
    # UIT-R BS.1770 : 997 Hz à pleine échelle sur un seul côté se lit -3,01.
    left = _sine(0)
    left[:, 1] = 0
    assert _measure(tmp_path, left).lufs == pytest.approx(-3.01, abs=0.05)
    # Un mono sort des deux enceintes : aussi fort que le même son en stéréo.
    assert _measure(tmp_path, _sine(-23, sides=1)).lufs == pytest.approx(-23, abs=0.1)


def test_les_silences_ne_comptent_pas(tmp_path):
    # EBU Tech 3341, cas 3 : 10 s à -36, 60 s à -23, 10 s à -36 se lit -23.
    data = np.concatenate([_sine(-36, 10), _sine(-23, 60), _sine(-36, 10)])
    assert _measure(tmp_path, data).lufs == pytest.approx(-23, abs=0.1)
    assert _measure(tmp_path, np.zeros((RATE, 2))).lufs is None
    assert loudness.proposed_gain(loudness.Loudness(None, -90)) == 0


def test_un_bruitage_de_cent_millisecondes_se_mesure(tmp_path):
    assert _measure(tmp_path, _sine(-6, 0.1)).lufs == pytest.approx(-12, abs=0.3)


@pytest.mark.parametrize(
    "lufs, peak, gain",
    [
        (-10, -0.1, -8),  # trop fort : baissé
        (-30, -20, 12),  # trop faible, de la place : monté
        (-30, -6, 5),  # trop faible, peu de place : monté jusqu'au plafond seulement
        (-30, 0, 0),  # déjà au maximum : laissé, jamais baissé
        (-18.3, -9, 0),  # écart inaudible : rien à proposer
    ],
)
def test_la_proposition_s_arrete_au_plafond(lufs, peak, gain):
    assert loudness.proposed_gain(loudness.Loudness(lufs, peak)) == pytest.approx(gain)


def test_une_correction_venue_d_ailleurs_ne_sature_pas():
    data = _sine(-6).astype("float32")
    loudness.apply(data, 60)
    assert np.abs(data).max() == pytest.approx(10 ** (-1 / 20), abs=1e-3)
    full = _sine(0).astype("float32")
    before = full.copy()
    loudness.apply(full, 6)
    assert np.array_equal(full, before)


# --- dans un projet -----------------------------------------------------------------


@pytest.fixture
def sounds(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    audio._cache.clear()
    sf.write(tmp_path / "fort.wav", _sine(-6), RATE)
    sf.write(tmp_path / "faible.wav", _sine(-40), RATE)
    yield tmp_path
    audio._cache.clear()


@pytest.fixture
def session(client, sounds):
    with Session(corrections._engine) as opened:
        view = View(name="Régie", project_id=1, init_script="await pl.audio.play('faible.wav')")
        opened.add(view)
        opened.flush()
        widget = Widget(view_id=view.id, local_no=1, kind="pad", layout={}, style={})
        opened.add(widget)
        opened.flush()
        nodes = [{"id": "a", "type": "audio_output", "data": {"file": "fort.wav"}}]
        opened.add(BlockFlow(widget_id=widget.id, graph_data={"nodes": nodes, "edges": []}))
        opened.commit()
        yield opened


def _lines(client, project_id: int = 1) -> dict[str, dict]:
    for _ in range(500):
        lines = client.get(f"/api/audio/levels?project_id={project_id}").json()["sounds"]
        if all(line["state"] != "pending" for line in lines):
            return {line["file"]: line for line in lines}
        time.sleep(0.01)
    raise AssertionError("mesure jamais finie")


def _accept(client, *names: str, project_id: int = 1):
    return client.post("/api/audio/levels/accept", json={"project_id": project_id, "files": list(names)})


def _peak(name: str) -> float:
    return float(np.abs(asyncio.run(audio.load(name))[0]).max())


def test_accepter_puis_retirer(client, session, sounds):
    original = (sounds / "fort.wav").read_bytes()
    before = asyncio.run(audio.load("fort.wav"))[0]
    lines = _lines(client)
    assert lines["fort.wav"]["proposal"] == pytest.approx(-12, abs=0.2)
    assert lines["faible.wav"]["proposal"] == pytest.approx(22, abs=0.2)  # nommé dans un script
    assert np.array_equal(asyncio.run(audio.load("fort.wav"))[0], before)  # proposer ne change rien

    assert _accept(client, "fort.wav").status_code == 200
    playing = before.copy()
    assert _peak("fort.wav") == pytest.approx(10 ** (-18 / 20), abs=0.005)
    assert np.array_equal(before, playing)  # un son en cours garde ses données
    assert _peak("faible.wav") == pytest.approx(0.01, abs=1e-3)  # les autres sons, tels quels

    key = _lines(client)["fort.wav"]["sound"]
    client.post("/api/audio/levels/remove", json={"project_id": 1, "sounds": [key]})
    assert np.array_equal(asyncio.run(audio.load("fort.wav"))[0], before)
    assert (sounds / "fort.wav").read_bytes() == original


def test_la_correction_suit_le_son_pas_son_nom(client, session, sounds):
    _lines(client)
    _accept(client, "fort.wav")
    client.post("/api/audio/files/folder", data={"dir": "", "name": "acte 2"})
    client.post("/api/audio/files/move", data={"path": "fort.wav", "dir": "acte 2", "name": "orage.wav"})
    assert _peak("acte 2/orage.wav") == pytest.approx(10 ** (-18 / 20), abs=0.005)
    sf.write(sounds / "fort.wav", _sine(-6, 1), RATE)  # un autre son sous l'ancien nom
    assert _peak("fort.wav") == pytest.approx(10 ** (-6 / 20), abs=0.005)


def test_elle_part_avec_l_export_et_revient_a_l_import(client, session):
    _lines(client)
    _accept(client, "fort.wav")
    archive = client.get("/api/projects/1/export").content
    for row in session.exec(select(Entity)).all():
        session.delete(row)
    session.commit()
    assert _peak("fort.wav") == pytest.approx(0.5, abs=0.005)
    done = client.post("/api/projects/import", files={"file": ("x.zip", io.BytesIO(archive))}).json()
    assert _lines(client, done["project_id"])["fort.wav"]["here"]
    assert _peak("fort.wav") == pytest.approx(10 ** (-18 / 20), abs=0.005)


def test_deux_projets_partagent_le_son(client, session):
    session.add(Project(id=2, name="Autre"))
    session.commit()
    view = View(name="Autre", project_id=2, init_script="await pl.audio.play('fort.wav')")
    session.add(view)
    session.commit()
    _lines(client)
    _accept(client, "fort.wav")
    line = _lines(client, 2)["fort.wav"]
    assert line["gain"] is not None and not line["here"]
    _accept(client, "fort.wav", project_id=2)
    _accept(client, "fort.wav", project_id=2)
    assert len(session.exec(select(Entity)).all()) == 2
    client.post("/api/audio/levels/remove", json={"project_id": 2, "sounds": [line["sound"]]})
    assert _lines(client)["fort.wav"]["gain"] is None


def test_fichier_absent_illisible_ou_sorti_du_projet(client, session, sounds):
    _lines(client)
    _accept(client, "fort.wav")
    flow = session.exec(select(BlockFlow)).one()
    nodes = [{"id": str(i), "type": "audio_output", "data": {"file": f}} for i, f in enumerate(["parti.wav", "abime.wav"])]
    flow.graph_data = {"nodes": nodes, "edges": []}
    session.add(flow)
    session.commit()
    (sounds / "abime.wav").write_bytes(b"pas du son")
    lines = _lines(client)
    assert {name: line["state"] for name, line in lines.items()} == {
        "parti.wav": "missing", "abime.wav": "unreadable", "faible.wav": "measured", "fort.wav": "unused",
    }


def test_une_correction_abimee_n_empeche_ni_les_autres_ni_le_son(client, session):
    _lines(client)
    _accept(client, "fort.wav")
    session.add(Entity(kind=corrections.KIND, name="abîmée", project_id=1, data={"sound": 3, "gain_db": "fort"}))
    session.commit()
    assert _peak("fort.wav") == pytest.approx(10 ** (-18 / 20), abs=0.005)
    assert client.get("/api/audio/levels?project_id=1").status_code == 200
    bad = client.post("/api/entities/audio_level", json={"name": "x", "data": {"gain_db": 3}})
    assert bad.status_code == 422


def test_une_base_illisible_laisse_partir_le_son(sounds, monkeypatch):
    monkeypatch.setattr(corrections, "_engine", None)
    assert _peak("fort.wav") == pytest.approx(0.5, abs=0.005)


def test_refuse_quand_le_spectacle_est_verrouille(client, session, monkeypatch):
    _lines(client)
    monkeypatch.setattr(guard, "_locked", True)
    assert _accept(client, "fort.wav").status_code == 423
    assert client.get("/api/audio/levels?project_id=1").status_code == 200
