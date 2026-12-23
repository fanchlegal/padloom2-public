"""La vue d'exemple « Pupitre lumière » jouée pour de bon : ses blocs, sur le projet importé, et les canaux qui sortent."""

import asyncio

import pytest
import runtime_state
from blocks import run_flow
from blocks.view_init import run_init_script
from models import BlockFlow, Entity, View, Widget
from packs.dmx import effects, grand_master, state, submasters
from packs.dmx import transport as dmx
from packs.dmx.api import _fade_owner
from packs.exemples import premier_lancement
from packs.exemples.vues import pupitre
from sqlmodel import Session, select
from test_exemples import _base

COULEUR = ("red", "green", "blue")


def _oublier() -> None:
    grand_master.reset()
    submasters.reset()
    state.leave_blind(apply=False)
    state.select_fixtures([])
    for memoire in (state._touched, state._recalled, state._programmer_values, dmx._buffers, _fade_owner):
        memoire.clear()
    runtime_state._store.clear()


class Pupitre:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.vue = session.exec(select(View).where(View.name == pupitre.TITRE)).one()
        self.widgets = list(session.exec(select(Widget).where(Widget.view_id == self.vue.id)))
        self.projecteurs = {e.name: e.data for e in session.exec(select(Entity).where(Entity.kind == "fixture"))}

    async def ouvrir(self) -> None:
        await run_init_script(self.session, self.vue)

    async def toucher(self, label: str, **geste: float) -> None:
        # Un pad et un fader ont parfois le même nom : la valeur du geste les départage.
        sorte = "xy" if "x" in geste else "slider" if "v" in geste else "pad"
        [widget] = [w for w in self.widgets if w.kind == sorte and w.style["label"] == label]
        graphe = self.session.exec(select(BlockFlow).where(BlockFlow.widget_id == widget.id)).one().graph_data
        ctx = {"widget_id": widget.id, "view_id": self.vue.id, "project_id": self.vue.project_id, **geste}
        journal = await run_flow(graphe, ctx, self.session)
        # « Annulé » : un fondu repris en route par un autre geste.
        assert [e for e in journal.steps if e.error not in (None, "annulé")] == []

    def lire(self, projecteur: str, *roles: str) -> list[int]:
        p = self.projecteurs[projecteur]
        return [dmx.get_channels(p["device_id"])[p["base_channel"] + p["roles"][r] - 1] for r in roles or ("dimmer",)]

    def sortie(self) -> list[int]:
        return list(dmx.get_channels(self.projecteurs["Lyre"]["device_id"]))

    def memoires(self) -> dict[str, list[dict]]:
        self.session.expire_all()
        return {e.name: e.data["entries"] for e in self.session.exec(select(Entity).where(Entity.kind == "scene"))}

    def couleur(self, label: str) -> str:
        self.session.expire_all()
        return next(w.style["color"] for w in self.widgets if w.kind == "pad" and w.style["label"] == label)


@pytest.fixture(scope="module")
def installation(tmp_path_factory):
    with pytest.MonkeyPatch.context() as monkeypatch:
        engine = _base(tmp_path_factory.mktemp("exemples"), monkeypatch)
        premier_lancement.run(engine)
        yield engine


@pytest.fixture
def pupitre_ouvert(client, installation, monkeypatch):
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)  # rien ne sort sur le réseau
    sleep = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda s, *a: sleep(min(s, 0.02), *a))
    _oublier()
    connexion = installation.connect()
    transaction = connexion.begin()  # chaque essai repart du projet livré
    with Session(connexion, join_transaction_mode="create_savepoint") as session:
        yield Pupitre(session)
    transaction.rollback()
    connexion.close()
    _oublier()


def test_composer_enregistrer_eteindre_rappeler(pupitre_ouvert):
    p = pupitre_ouvert
    avant = p.memoires()

    async def essai():
        await p.ouvrir()
        assert p.lire("Par 1", "dimmer", *COULEUR) == [0, 255, 255, 255]
        await p.toucher("Contres")
        await p.toucher("Bleu")
        await p.toucher("Intensité", v=0.8)
        await p.toucher("Aucun")
        await p.toucher("Lyre")
        await p.toucher("Intensité", v=1)
        await p.toucher("Lyre", x=0.2, y=1)
        composee = p.sortie()
        assert p.lire("Contre cour", "dimmer", *COULEUR) == [204, 30, 60, 255]
        assert p.lire("Lyre", "dimmer", "pan", "tilt") == [255, 51, 255]
        await p.toucher("ENREGISTRER")
        await p.toucher("Mém. 9")
        assert p.sortie() == composee
        await p.toucher("TOUT À ZÉRO")
        assert all(p.lire(nom) == [0] for nom in p.projecteurs)
        await p.toucher("Mém. 9")
        assert p.sortie() == composee

        # Aussitôt après, une seule retouche : la seconde mémoire est complète elle aussi.
        await p.toucher("Faces")
        await p.toucher("Intensité", v=0.4)
        retouchee = p.sortie()
        await p.toucher("ENREGISTRER")
        await p.toucher("Mém. 10")
        await p.toucher("Mém. 4")
        await p.toucher("Mém. 10")
        assert p.sortie() == retouchee
        await p.toucher("Mém. 9")
        assert p.sortie() == composee

    asyncio.run(essai())
    apres = p.memoires()
    changees = {nom for nom in apres if apres[nom] != avant[nom]}
    assert apres.keys() == avant.keys() and changees == {"Pupitre : mémoire 9", "Pupitre : mémoire 10"}


def test_en_aveugle_rien_ne_sort_avant_d_appliquer(pupitre_ouvert):
    p = pupitre_ouvert

    async def essai():
        await p.ouvrir()
        await p.toucher("Mém. 1")
        salle = p.sortie()
        await p.toucher("AVEUGLE")
        await p.toucher("Mém. 2")
        await p.toucher("Pars")
        await p.toucher("Rouge")
        await p.toucher("Intensité", v=1)
        await p.toucher("ENREGISTRER")
        await p.toucher("Mém. 11")
        assert p.sortie() == salle
        await p.toucher("Annuler")
        assert p.sortie() == salle
        # La mémoire en place est de nouveau la première : c'est elle que l'on corrige.
        faites = p.memoires()
        await p.toucher("Intensité", v=0.5)
        await p.toucher("CORRIGER")
        corrigees = p.memoires()
        assert {n for n in faites if faites[n] != corrigees[n]} == {"Pupitre : mémoire 1"}

        salle = p.sortie()
        await p.toucher("AVEUGLE")
        await p.toucher("Mém. 11")
        assert p.sortie() == salle
        await p.toucher("Appliquer")
        assert p.lire("Par 3", "dimmer", *COULEUR) == [255, 255, 20, 20]
        assert p.lire("Douche") == [120] and p.lire("Face jardin") == [0]

    asyncio.run(essai())


def test_corriger_ne_change_que_la_retouche(pupitre_ouvert):
    p = pupitre_ouvert

    async def essai():
        await p.ouvrir()
        avant = p.memoires()
        await p.toucher("CORRIGER")  # rien n'est en place
        await p.toucher("Mém. 12")  # vide : rien à rappeler
        await p.toucher("CORRIGER")
        assert p.memoires() == avant
        await p.toucher("Mém. 3")
        await p.toucher("CORRIGER")  # rien n'a été retouché
        assert p.memoires() == avant
        await p.toucher("Aucun")
        await p.toucher("Par 1")
        await p.toucher("Intensité", v=0.2)
        await p.toucher("CORRIGER")
        apres = p.memoires()
        nom = "Pupitre : mémoire 3"
        differences = [(a, b) for a, b in zip(avant[nom], apres[nom]) if a != b]
        assert [b["value"] for _, b in differences] == [51]
        assert {n for n in avant if avant[n] != apres[n]} == {nom}

    asyncio.run(essai())


def test_reperer_suit_le_choix_et_n_entre_dans_aucune_memoire(pupitre_ouvert):
    p = pupitre_ouvert

    async def essai():
        await p.ouvrir()
        await p.toucher("Mém. 2")
        salle = p.sortie()
        await p.toucher("Aucun")
        await p.toucher("REPÉRER")
        assert p.sortie() == salle
        await p.toucher("Par 1")
        await asyncio.sleep(0.05)
        assert p.lire("Par 1", "dimmer", *COULEUR) == [255] * 4
        await p.toucher("Par 1")
        await p.toucher("Par 2")
        await asyncio.sleep(0.05)
        assert p.lire("Par 1") == [150] and p.lire("Par 2") == [255]
        await p.toucher("ENREGISTRER")
        await p.toucher("Mém. 8")
        assert p.sortie() == salle and "highlight" not in effects._running

    asyncio.run(essai())
    memoires = {nom: {e["channel"]: e["value"] for e in entries} for nom, entries in p.memoires().items()}
    assert memoires["Pupitre : mémoire 8"] == memoires["Pupitre : mémoire 2"]


def test_rouvrir_la_vue_garde_la_lumiere_et_l_accueil_la_remet_a_zero(pupitre_ouvert):
    p = pupitre_ouvert

    async def essai():
        await p.ouvrir()
        await p.toucher("Mém. 1")
        await p.toucher("AVEUGLE")
        salle = p.sortie()
        await p.ouvrir()
        assert p.sortie() == salle and state.is_blind()
        accueil = p.session.exec(select(View).where(View.name == "Accueil")).one()
        premier = p.session.exec(select(Widget).where(Widget.view_id == accueil.id, Widget.local_no == 1)).one()
        graphe = p.session.exec(select(BlockFlow).where(BlockFlow.widget_id == premier.id)).one().graph_data
        ctx = {"widget_id": premier.id, "view_id": accueil.id, "project_id": accueil.project_id}
        await run_flow(graphe, ctx, p.session, entry_name="place nette")
        assert not state.is_blind()
        assert all(p.lire(nom) == [0] for nom in p.projecteurs)
        await p.ouvrir()
        assert p.lire("Contre cour", *COULEUR) == [255, 255, 255]

    asyncio.run(essai())


def test_ses_memoires_ne_servent_qu_a_elle(installation):
    with Session(installation) as session:
        vue = session.exec(select(View).where(View.name == pupitre.TITRE)).one()
        memoires = {
            e.id for e in session.exec(select(Entity).where(Entity.kind == "scene")) if e.name.startswith("Pupitre : ")
        }
        assert len(memoires) == pupitre.MEMOIRES
        for flow, widget in session.exec(select(BlockFlow, Widget).where(BlockFlow.widget_id == Widget.id)):
            citees = {n["data"]["scene_id"] for n in flow.graph_data["nodes"] if "scene_id" in n["data"]}
            assert citees <= memoires if widget.view_id == vue.id else not citees & memoires
