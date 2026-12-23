"""Renommer, déplacer ou supprimer un fichier sans casser ce qui le joue (BUG-117), et ne pas laisser
entrer un son qui ne se lira jamais (BUG-116)."""

import io

import numpy as np
import pytest
import soundfile as sf
from sqlmodel import Session, select

from models import BlockFlow, Entity, Project, View, ViewVersion, Widget
from packs.audio import corrections, engine, files, usages

OLD = "acte 1/orage.wav"


@pytest.fixture
def sounds(client, tmp_path, monkeypatch):
    monkeypatch.setattr(files, "AUDIO_FILES_DIR", tmp_path)
    for name in ("acte 1", "acte 2", "projection"):
        (tmp_path / name).mkdir()
    for name in (OLD, "acte 1/pluie.wav", "orage.wav", "projection/ciel.jpg"):
        (tmp_path / name).write_bytes(b"\xff\xd8\xff" if name.endswith("jpg") else b"son")
    return tmp_path


def _flow(*blocks) -> dict:
    return {"nodes": [{"id": str(i), "type": t, "data": d} for i, (t, d) in enumerate(blocks)], "edges": []}


@pytest.fixture
def session(client, sounds):
    """Le même son partout où un bloc peut se trouver, dans deux projets."""
    with Session(corrections._engine) as opened:
        opened.add(Project(id=2, name="Tournée"))
        code = 'await pl.audio.play("acte 1/orage.wav")\nx = "l\'orage"\n'
        show = View(name="Régie", project_id=1, init_script=code)
        other = View(name="Hall", project_id=2)
        model = View(name="Type", is_template=True)
        opened.add_all([show, other, model])
        opened.flush()
        for view, blocks in (
            (show, [("audio_output", {"file": OLD, "volume": 80}), ("audio_preload", {"file": OLD})]),
            (show, [("audio_output", {"file": "orage.wav"}), ("script", {"code": code})]),
            (show, [("project_image", {"image": "projection/ciel.jpg"})]),
            (other, [("audio_toggle", {"file": str(sounds / OLD)})]),
            (model, [("audio_excerpt", {"file": "acte 1/pluie.wav"})]),
        ):
            widget = Widget(view_id=view.id, local_no=1, kind="pad", layout={}, style={"label": "Pad"})
            opened.add(widget)
            opened.flush()
            opened.add(BlockFlow(widget_id=widget.id, graph_data=_flow(*blocks)))
        step = {"id": "b", "type": "audio_output", "config": {"file": OLD}, "track_id": "t", "start": 1}
        opened.add(Entity(kind="sequence", name="Tempête", project_id=1, data={"tracks": [], "blocks": [step]}))
        saved = {"widgets": [{"id": 1, "kind": "pad", "graph_data": _flow(("audio_output", {"file": OLD}))}]}
        opened.add(ViewVersion(view_id=show.id, name="Avant", data=saved | {"init_script": None}))
        opened.commit()
        yield opened


def _move(client, path: str, dir: str, name: str | None = None):
    return client.post("/api/audio/files/move", data={"path": path, "dir": dir} | ({"name": name} if name else {}))


def _played(session: Session) -> list[str]:
    """Tous les chemins que portent les blocs, où qu'ils soient."""
    session.expire_all()
    found = []
    for table, column in ((BlockFlow, "graph_data"), (Entity, "data"), (ViewVersion, "data")):
        for row in session.exec(select(table)).all():
            for _, config in usages._blocks(getattr(row, column)):
                found += [config[k] for k in ("file", "image") if k in config]
    return found


def test_un_son_renomme_est_suivi_partout_sauf_dans_les_scripts(client, session, sounds):
    answer = _move(client, OLD, "acte 2", "tonnerre.wav").json()
    assert answer["path"] == "acte 2/tonnerre.wav"
    usage = answer["usage"]
    assert usage["blocks"] == 5
    assert usage["places"] == [
        "Projet « Défaut », vue « Régie » → Pad (#1) (2 blocs)",
        "Projet « Tournée », vue « Hall » → Pad (#1)",
        "Projet « Défaut », Séquences → Tempête",
        "Projet « Défaut », vue « Régie », version gardée « Avant »",
    ]
    assert usage["scripts"] == [
        "Projet « Défaut », vue « Régie » → script de démarrage",
        "Projet « Défaut », vue « Régie » → Pad (#1)",
    ]
    played = _played(session)
    assert played.count("acte 2/tonnerre.wav") == 4
    assert str(sounds / "acte 2/tonnerre.wav") in played  # un chemin complet le reste
    assert {"orage.wav", "acte 1/pluie.wav", "projection/ciel.jpg"} <= set(played)  # les autres, intacts
    assert OLD not in played and str(sounds / OLD) not in played
    first = session.exec(select(BlockFlow)).first().graph_data["nodes"][0]
    assert first["data"] == {"file": "acte 2/tonnerre.wav", "volume": 80}
    assert "acte 1/orage.wav" in session.exec(select(View)).first().init_script


def test_un_dossier_renomme_emmene_tous_ses_sons(client, session):
    assert _move(client, "acte 1", "acte 2", "scène").json()["usage"]["blocks"] == 6
    played = _played(session)
    assert played.count("acte 2/scène/orage.wav") == 4 and "acte 2/scène/pluie.wav" in played
    assert not [name for name in played if "acte 1" in name]


def test_un_nom_qui_commence_pareil_n_est_pas_dedans(client, session, sounds):
    (sounds / "acte").mkdir()
    assert _move(client, "acte", "", "autre").json()["usage"]["blocks"] == 0


def test_si_la_base_refuse_le_fichier_garde_son_nom(client, session, sounds, monkeypatch):
    def refuse(*_):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(usages, "follow", refuse)
    with pytest.raises(RuntimeError):
        _move(client, OLD, "acte 2")
    assert (sounds / OLD).is_file() and not (sounds / "acte 2/orage.wav").exists()
    assert OLD in _played(session)


def test_avant_de_supprimer_on_sait_qui_le_joue(client, session):
    usage = client.get("/api/audio/files/usage", params={"path": OLD}).json()
    assert usage["blocks"] == 5 and len(usage["scripts"]) == 2
    assert client.get("/api/audio/files/usage", params={"path": "acte 2"}).json()["blocks"] == 0
    assert client.get("/api/audio/files/usage", params={"path": "../x"}).status_code == 400
    assert OLD in _played(session)  # regarder ne change rien


def test_le_dossier_des_images_ne_change_pas_de_nom(client, session, sounds):
    answer = _move(client, "projection", "", "photos")
    assert answer.status_code == 409 and "projection" in answer.json()["detail"]
    assert _move(client, "projection", "acte 1").status_code == 409
    assert (sounds / "projection/ciel.jpg").is_file()
    usage = client.get("/api/projection/usage", params={"name": "ciel.jpg"}).json()
    assert usage == {"blocks": 1, "places": ["Projet « Défaut », vue « Régie » → Pad (#1)"], "scripts": []}
    assert client.get("/api/projection/usage", params={"name": "autre.jpg"}).json()["blocks"] == 0


def test_un_script_long_ou_faux_ne_gene_pas(client, session):
    odd = ['x = "' + "a" * 5000 + '"', "si (", r'"\0"', 'y = "."']
    session.add_all([View(name=f"v{i}", project_id=1, init_script=code) for i, code in enumerate(odd)])
    session.commit()
    assert len(client.get("/api/audio/files/usage", params={"path": OLD}).json()["scripts"]) == 2


# --- les formats --------------------------------------------------------------------

M4A = b"\x00\x00\x00\x1cftypM4A \x00\x00\x02\x00M4A isomiso2" + b"\x00" * 200


def _upload(client, name: str, content: bytes):
    return client.post("/api/audio/files/upload", files={"file": (name, content, "audio/mp4")})


@pytest.mark.parametrize("suffix", sorted(files._PLAYABLE))
def test_chaque_format_accepte_se_joue_vraiment(client, sounds, suffix):
    buffer = io.BytesIO()
    tone = 0.5 * np.sin(np.arange(8000) / 10)
    sf.write(buffer, tone, 44100, format={"AIF": "AIFF"}.get(suffix[1:].upper(), suffix[1:].upper()))
    answer = _upload(client, f"son{suffix}", buffer.getvalue())
    assert answer.status_code == 201
    data, rate = engine._decode(files.resolve_audio_path(answer.json()["path"]))
    assert rate == 44100 and abs(data).max() > 0.3


def test_un_m4a_est_refuse_a_l_import_meme_renomme(client, sounds):
    answer = _upload(client, "Générique.m4a", M4A)
    assert answer.status_code == 415
    assert "(M4A). Convertis-le en WAV, FLAC ou MP3" in answer.json()["detail"]
    for name in ("Générique.mp3", "abîmé.wav"):
        assert "ne se lit pas" in _upload(client, name, M4A).json()["detail"]
    assert not [p for p in sounds.iterdir() if p.is_file() and p.name != "orage.wav"]


def test_un_m4a_deja_la_est_signale(client, session, sounds):
    (sounds / "vieux.m4a").write_bytes(M4A)
    assert "vieux.m4a" in [e["name"] for e in client.get("/api/audio/files").json()["entries"]]
    for name in (OLD, "orage.wav"):
        sf.write(sounds / name, np.zeros(800), 8000)
    view = View(name="Final", project_id=1, init_script="await pl.audio.play('vieux.m4a')")
    session.add(view)
    session.commit()

    def told() -> list[dict]:
        found = client.get("/api/verification/1").json()["problemes"]
        return [p for p in found if "ne se lira pas" in p["texte"]]

    [problem] = told()  # par un script de démarrage : pas de bloc à montrer
    assert "« vieux.m4a »" in problem["texte"] and problem["lien"] == "/p/audio"
    widget = Widget(view_id=view.id, local_no=1, kind="pad", layout={}, style={"label": "Salut"})
    session.add(widget)
    session.flush()
    graph = _flow(("trigger", {}), ("audio_output", {"file": "vieux.m4a"}))
    graph["edges"] = [{"id": "e", "source": "0", "target": "1"}]
    session.add(BlockFlow(widget_id=widget.id, graph_data=graph))
    session.commit()
    [problem] = told()
    assert problem["lieu"] == "Vue « Final » → Salut (#1)" and problem["lien"] == f"/widgets/{widget.id}/blocks"
