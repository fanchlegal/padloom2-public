"""Le projet « Exemples » : complet, importable, et ajouté aux seules installations neuves."""

import asyncio
from functools import cache

from sqlmodel import Session, SQLModel, create_engine, select

import live
import pack_loader
from blocks import library, run_flow
from models import BlockFlow, Device, Entity, Project, View, Widget
from packs.audio import files as audio_files
from packs.exemples import contenu, premier_lancement
from packs.sequences.schemas import SequenceCreate

# Packs propres à une installation, absents de la version publique.
PRIVES = {"candle", "chauffage", "radio"}

_projet = cache(contenu.build)  # trois secondes à fabriquer : une fois pour tous ceux qui ne font que lire


def _existant() -> tuple[set[str], set[str]]:
    blocs, widgets = set(), set()
    for pack in pack_loader.pack_dirs():
        if pack.name in PRIVES:
            continue
        for file in (pack / "blocks").glob("*.py"):
            # `test.py` : bloc d'essai local, hors git.
            if not file.stem.startswith("_") and file.stem != "test":
                blocs.add(file.stem)
        widgets |= {meta.parent.name for meta in (pack / "widgets").glob("*/meta.ts")}
    return blocs, widgets


def _montre() -> tuple[set[str], set[str]]:
    widgets = [w for v in _projet().archive.views for w in v.widgets]
    blocs = {n["type"] for w in widgets if w.flow for n in w.flow["nodes"]}
    return blocs - {"trigger", "call_entry"}, {w.kind for w in widgets}


def test_les_briques_posees_existent():
    for sorte, existant, montre in zip(("blocs", "widgets"), _existant(), _montre()):
        assert montre <= existant, f"{sorte} inconnus : {sorted(montre - existant)}"


def test_les_reglages_et_les_liens_existent():
    """Un champ renommé dans un bloc laisserait un exemple qui ne règle plus rien."""
    for vue in _projet().archive.views:
        for widget in vue.widgets:
            if not widget.flow:
                continue
            nodes = {n["id"]: n for n in widget.flow["nodes"]}
            for node in nodes.values():
                if node["type"] in ("trigger", "call_entry"):
                    continue
                champs = {f["key"] for f in library.get_meta(node["type"])["fields"]}
                assert set(node["data"]) <= champs, (vue.name, widget.style.get("label"), node)
            for edge in widget.flow["edges"]:
                source = nodes[edge["source"]]["type"]
                sorties = ["default"] if source in ("trigger", "call_entry") else library.get_meta(source)["outputs"]
                assert edge["sourceHandle"] in sorties, (vue.name, widget.style.get("label"), edge)


def test_les_sequences_sont_justes():
    """L'import ne relit pas une timeline : une piste inconnue ou un réglage renommé passerait sans rien dire."""
    sequences = [e for e in _projet().archive.entities if e.kind == "sequence"]
    assert sequences
    for sequence in sequences:
        for bloc in SequenceCreate(name=sequence.name, **sequence.data).blocks:
            assert set(bloc.config) <= {f["key"] for f in library.get_meta(bloc.type)["fields"]}, bloc


def test_les_sons_sont_toujours_les_memes():
    """Un son différent à chaque fabrication serait recopié sous un autre nom à chaque import."""
    un, deux = _projet().sounds, contenu.build().sounds
    assert un == deux
    assert sum(map(len, un.values())) < 20_000_000  # écrits au premier démarrage


def test_les_fichiers_cites_sont_livres():
    projet = _projet()
    reglages = [n["data"] for v in projet.archive.views for w in v.widgets if w.flow for n in w.flow["nodes"]]
    reglages += [b["config"] for e in projet.archive.entities for b in e.data.get("blocks", [])]
    cites = {r.get(champ) for r in reglages for champ in ("file", "image", "video")}
    assert cites - {None} == set(projet.sounds)


def test_les_widgets_tiennent_sans_se_chevaucher():
    for vue in _projet().archive.views:
        prises: dict[tuple[int, int], str] = {}
        for w in vue.widgets:
            for col in range(w.layout["col"], w.layout["col"] + w.layout["colspan"]):
                for row in range(w.layout["row"], w.layout["row"] + w.layout["rowspan"]):
                    assert col < vue.canvas_config["cols"] and row < vue.canvas_config["rows"], (vue.name, w)
                    assert (col, row) not in prises, (vue.name, w.style, prises.get((col, row)))
                    prises[col, row] = w.style.get("label", w.kind)


def test_les_coulisses_ne_lancent_rien():
    [vue] = [v for v in _projet().archive.views if v.name == "Coulisses"]
    assert not any(w.flow for w in vue.widgets)
    assert "conduite_go" not in {w.kind for w in vue.widgets}


def test_theatre_et_les_coulisses_se_parlent():
    """Deux fois le même nom, et chaque écran dirait « Personne en face »."""
    noms = {
        v.name: w.style["label"] for v in _projet().archive.views for w in v.widgets if w.kind == "messages"
    }
    assert noms == {"Théâtre": "Régie", "Coulisses": "Plateau"}


def test_l_accueil_montre_chaque_vue_sans_case_vide():
    accueil = next(v for v in _projet().archive.views if v.name == "Accueil")
    assert len(accueil.widgets) == len(contenu.VUES)
    cases = accueil.canvas_config["cols"] * accueil.canvas_config["rows"]
    assert sum(w.layout["colspan"] * w.layout["rowspan"] for w in accueil.widgets) == cases


def _base(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'essai.db'}")
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(premier_lancement, "_marker", lambda: tmp_path / "exemples-ajoutes")
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "audio")
    import extensions

    stores = {name: tmp_path / "audio" for name in extensions.file_stores()}
    monkeypatch.setattr(extensions, "file_stores", lambda: stores)
    with Session(engine) as session:
        session.add(Project(name="Défaut"))
        session.commit()
    return engine


def test_installation_neuve(client, tmp_path, monkeypatch):
    engine = _base(tmp_path, monkeypatch)
    avertissements = []
    installer = premier_lancement.install
    monkeypatch.setattr(premier_lancement, "install", lambda s: avertissements.extend(installer(s)) or [])
    premier_lancement.run(engine)
    premier_lancement.run(engine)  # le lancement suivant n'en ajoute pas un second

    assert avertissements == []
    with Session(engine) as session:
        assert [p.name for p in session.exec(select(Project))] == ["Défaut", "Exemples"]
        vues = {v.id for v in session.exec(select(View))}
        assert len(vues) == len(contenu.VUES) + 1
        assert {d.config["host"] for d in session.exec(select(Device)) if "host" in d.config} == {"127.0.0.1"}
        # Les boutons de l'accueil mènent aux vues importées, pas aux numéros d'origine.
        cibles = [
            n["data"]["target_view_id"]
            for f in session.exec(select(BlockFlow)) for n in f.graph_data["nodes"] if n["type"] == "switch_view"
        ]
        assert cibles and set(cibles) <= vues
    assert (tmp_path / "audio/exemples/pluie.flac").stat().st_size > 100_000


class _Ecran:
    def __init__(self):
        self.recu = []

    async def send_json(self, message):
        self.recu.append(message)


def test_ouvrir_les_coulisses_ne_change_que_les_ecrans_de_l_accueil(client, tmp_path, monkeypatch):
    engine = _base(tmp_path, monkeypatch)
    premier_lancement.run(engine)
    with Session(engine) as session:
        session.add(View(name="Coulisses", project_id=1))  # celles d'un autre projet
        session.commit()
        accueil, coulisses, theatre = (
            session.exec(select(View).where(View.name == nom, View.project_id == 2)).one().id
            for nom in ("Accueil", "Coulisses", "Théâtre")
        )
        pad = next(
            w for w in session.exec(select(Widget).where(Widget.view_id == accueil)) if w.style["label"] == "Coulisses"
        )
        graphe = session.exec(select(BlockFlow).where(BlockFlow.widget_id == pad.id)).one().graph_data
        tablette, regie = _Ecran(), _Ecran()
        monkeypatch.setattr(live, "_connections", {tablette, regie})
        monkeypatch.setattr(live, "_connection_views", {tablette: accueil, regie: theatre})
        ctx = {"widget_id": pad.id, "view_id": accueil, "project_id": 2}
        journal = asyncio.run(run_flow(graphe, ctx, session))
        [suivi] = [
            w for w in session.exec(select(Widget).where(Widget.view_id == coulisses))
            if w.style.get("source_widget_id")
        ]
        # L'import a relié la conduite des coulisses à celle de Théâtre.
        suivie = session.get(Widget, suivi.style["source_widget_id"])
        assert (suivie.view_id, suivie.kind) == (theatre, "conduite_go")
    assert [etape.error for etape in journal.steps] == [None]
    assert tablette.recu == [{"type": "view_changed", "view_id": coulisses}]
    assert regie.recu == []


def test_la_sequence_importee_cite_les_objets_importes(client, tmp_path, monkeypatch):
    """Son, projecteurs et pad : l'import leur donne d'autres numéros, et un autre nom au fichier déjà pris."""
    engine = _base(tmp_path, monkeypatch)
    (tmp_path / "audio/exemples/musiques").mkdir(parents=True)
    (tmp_path / "audio/exemples/musiques/voyage.flac").write_bytes(b"un autre son")
    premier_lancement.run(engine)
    with Session(engine) as session:
        numero, attente = (
            session.exec(select(Entity).where(Entity.kind == "sequence", Entity.name == nom)).one()
            for nom in ("Le voyage", "Attente")
        )
        cites = {"audio_output": [], "projecteurs": set(), "trigger_widget": []}
        for bloc in numero.data["blocks"]:
            config = bloc["config"]
            if bloc["type"] == "audio_output":
                cites["audio_output"].append(config["file"])
            elif "fixture_ids" in config:
                for projecteur in (session.get(Entity, i) for i in config["fixture_ids"]):
                    assert projecteur.kind == "fixture"
                    cites["projecteurs"].add(projecteur.name)
            else:
                pad = session.get(Widget, config["widget_id"])
                assert session.get(View, pad.view_id).name == "Spectacle sur bande"
                cites["trigger_widget"].append(pad.style["label"])
        [fichier] = cites["audio_output"]
        assert fichier != "exemples/musiques/voyage.flac" and (tmp_path / "audio" / fichier).read_bytes()[:4] == b"fLaC"
        assert cites["projecteurs"] == {f"Par {n}" for n in range(1, 7)} | {"Face jardin", "Face cour"}
        assert cites["trigger_widget"] == ["Éclat"] * 4
        # Les pads qui s'allument avec une séquence désignent, eux aussi, les séquences importées.
        allumes = {w.style["sequence_id"] for w in session.exec(select(Widget).where(Widget.kind == "seqpad"))}
        assert allumes == {numero.id, attente.id}


def test_projet_supprime_ne_revient_pas(client, tmp_path, monkeypatch):
    engine = _base(tmp_path, monkeypatch)
    premier_lancement.run(engine)
    with Session(engine) as session:
        for model in (BlockFlow, Widget, View, Entity, Device):
            for row in session.exec(select(model)):
                session.delete(row)
            session.commit()
        session.delete(session.exec(select(Project).where(Project.name == "Exemples")).one())
        session.commit()
    premier_lancement.run(engine)
    with Session(engine) as session:
        assert len(session.exec(select(Project)).all()) == 1


def test_base_deja_utilisee_intacte(client, tmp_path, monkeypatch):
    engine = _base(tmp_path, monkeypatch)
    with Session(engine) as session:
        session.add(View(name="Ma régie", project_id=1))
        session.commit()
    premier_lancement.run(engine)
    with Session(engine) as session:
        assert len(session.exec(select(Project)).all()) == 1
        assert [v.name for v in session.exec(select(View))] == ["Ma régie"]
    assert (tmp_path / "exemples-ajoutes").exists()  # la vider plus tard ne l'en fait pas une neuve
