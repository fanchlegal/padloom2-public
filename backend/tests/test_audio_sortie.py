"""La sortie son choisie tient au redémarrage, par le nom de l'appareil (BUG-123)."""

import sys
from types import SimpleNamespace

import pytest
from sqlmodel import Session

from models import View
from packs.audio import corrections, sortie

HP = {"name": "Haut-parleurs", "hostapi": 0, "max_output_channels": 2}
MICRO = {"name": "Micro", "hostapi": 0, "max_output_channels": 0}
CARTE = {"name": "Carte USB", "hostapi": 0, "max_output_channels": 2}


@pytest.fixture
def plug(monkeypatch, tmp_path):
    """Une fausse carte son : `plug(...)` dit ce qui est branché, comme après un redémarrage."""
    monkeypatch.setattr(sortie, "_file", lambda: tmp_path / "sortie-audio.json")

    def _plug(*devices, apis=("Core Audio",)):
        def query(device=None, kind=None):
            return devices if kind is None else devices[0 if device is None else device]

        fake = SimpleNamespace(
            default=SimpleNamespace(device=[0, 0]),
            query_devices=query,
            query_hostapis=lambda: [{"name": a} for a in apis],
            check_output_settings=lambda device: None,
        )
        monkeypatch.setitem(sys.modules, "sounddevice", fake)
        sortie.load()

    return _plug


def test_le_choix_suit_l_appareil_quand_son_numero_change(plug):
    plug(HP, CARTE)
    assert sortie.index() is None and sortie.missing() is None
    sortie.choose(1)
    plug(HP, MICRO, CARTE)
    assert sortie.index() == 2 and sortie.missing() is None


def test_un_appareil_absent_est_dit_et_jamais_oublie(plug):
    plug(HP, CARTE)
    sortie.choose(1)
    plug(HP)
    assert sortie.index() is None and sortie.missing() == "Carte USB"
    plug(CARTE, HP)
    assert sortie.index() == 0
    sortie.choose(None)
    plug(CARTE, HP)
    assert sortie.index() is None and sortie.missing() is None


def test_le_meme_nom_sous_deux_systemes_audio(plug):
    twin = CARTE | {"hostapi": 1}
    plug(HP, CARTE, twin, apis=("MME", "Windows WASAPI"))
    sortie.choose(2)
    plug(CARTE, HP, twin, apis=("MME", "Windows WASAPI"))
    assert sortie.index() == 2


def test_sous_linux_le_numero_de_carte_dans_le_nom_ne_compte_pas(plug):
    plug(HP, CARTE | {"name": "Carte USB: - (hw:1,0)"})
    sortie.choose(1)
    plug(HP, CARTE | {"name": "Carte USB: - (hw:3,0)"})
    assert sortie.index() == 1


def test_un_fichier_abime_ne_bloque_pas_le_demarrage(plug):
    for content in ("{", "[]", '{"name": 1}', "null"):
        sortie._file().write_text(content)
        plug(HP)
        assert sortie.index() is None and sortie.missing() is None


def test_la_page_et_la_verification_le_disent(client, plug, monkeypatch):
    with Session(corrections._engine) as session:
        session.add(View(name="Régie", project_id=1, init_script="await pl.audio.play('a.mp3')"))
        session.commit()
    plug(HP, CARTE)
    assert client.get("/api/audio/output-device").json() == {"device": None, "missing": None}
    assert client.put("/api/audio/output-device", json={"device": 1}).json() == {"device": 1, "missing": None}
    assert client.put("/api/audio/output-device", json={"device": 9}).status_code == 400

    plug(HP)
    assert client.get("/api/audio/output-device").json() == {"device": None, "missing": "Carte USB"}
    [problem] = client.get("/api/verification/1").json()["problemes"]
    assert "« Carte USB », n'est pas là : le son sort par « Haut-parleurs »" in problem["texte"]

    # Disque plein : le choix vaut quand même, et on le sait.
    def full(*_):
        raise OSError("disque plein")

    monkeypatch.setattr(sortie.os, "replace", full)
    assert client.put("/api/audio/output-device", json={"device": 0}).status_code == 507
    assert client.get("/api/audio/output-device").json() == {"device": 0, "missing": None}
