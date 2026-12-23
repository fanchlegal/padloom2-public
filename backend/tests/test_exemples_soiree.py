"""La vue d'exemple « Soirée » jouée pour de bon : ses blocs, le volume de la musique et les canaux qui sortent."""

import asyncio
import time
from types import SimpleNamespace

import pytest
import runtime_state
from blocks import run_flow
from blocks.view_init import run_init_script
from models import BlockFlow, Entity, Project, View, Widget
from packs.audio import api as audio_api
from packs.audio import engine as audio
from packs.dmx import api as dmx_api
from packs.dmx import effects, grand_master
from packs.dmx import transport as dmx
from packs.exemples import materiel
from packs.exemples.projet import Projet
from packs.exemples.vues import soiree
from services.project_import import import_project
from sqlmodel import Session, SQLModel, create_engine, select

VITESSE = 40  # les fondus durent un quarantième de leur temps


class _Lecteur:
    """Un son qui dure jusqu'à son arrêt, ou jusqu'à ce qu'un autre l'ait remplacé en fondu."""

    async def play(self, file_path, on_ready=None, volume=1.0, **_):
        await asyncio.sleep(0.03)  # le décodage
        lecture = audio._PlaybackState(samplerate=1000, total_frames=5000, volume=volume)
        on_ready(lecture)
        lecture.fichier = file_path
        while not lecture.leaving:
            await asyncio.sleep(0.005)


class Soiree:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.vue = session.exec(select(View).where(View.name == soiree.TITRE)).one()
        self.widgets = {w.style["label"]: w for w in session.exec(select(Widget).where(Widget.view_id == self.vue.id))}
        self.taches: list[asyncio.Task] = []

    async def ouvrir(self) -> None:
        await run_init_script(self.session, self.vue)

    def toucher(self, label: str, **geste) -> asyncio.Task:
        """L'appui part et rend la main tout de suite, comme un doigt."""
        widget = self.widgets[label]
        graphe = self.session.exec(select(BlockFlow).where(BlockFlow.widget_id == widget.id)).one().graph_data
        ctx = {"widget_id": widget.id, "view_id": self.vue.id, "project_id": self.vue.project_id, **geste}
        self.taches.append(asyncio.create_task(run_flow(graphe, ctx, self.session)))
        return self.taches[-1]

    def musique(self, nom: str) -> None:
        self.toucher("Musiques", file=f"{nom}.flac")

    def joue(self) -> tuple[str, float] | None:
        lecture = audio.playback_of(soiree.GROUPE)
        return (lecture.fichier, round(lecture.volume, 2)) if lecture else None

    def etat(self, cle: str):
        return runtime_state.get(cle, scope="view", scope_id=self.vue.id)

    def niveaux(self) -> list[int]:
        projecteurs = [e.data for e in self.session.exec(select(Entity).where(Entity.kind == "fixture"))]
        return [dmx.get_channels(p["device_id"])[p["base_channel"] + p["roles"]["dimmer"] - 1] for p in projecteurs]


@pytest.fixture
def jouer(client, monkeypatch):
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    depart = time.monotonic()
    rapide = SimpleNamespace(monotonic=lambda: depart + (time.monotonic() - depart) * VITESSE)
    monkeypatch.setattr(audio_api, "time", rapide)
    monkeypatch.setattr(dmx_api, "time", rapide)
    monkeypatch.setattr(audio_api, "FADE_STEP", 0.002)
    monkeypatch.setattr(dmx_api, "FADE_STEP", 0.002)
    monkeypatch.setattr(dmx, "_write_artnet", lambda device_id: None)  # rien ne sort sur le réseau
    monkeypatch.setattr(audio, "_player", _Lecteur())

    async def preload(fichier):
        await asyncio.sleep(0.03)
        if "illisible" in fichier:
            raise ValueError("fichier illisible")

    monkeypatch.setattr(audio, "preload", preload)

    def oublier():
        grand_master.reset()
        for memoire in (dmx._buffers, dmx_api._fade_owner, audio._channels, runtime_state._store, effects._running):
            memoire.clear()

    oublier()
    projet = Projet("Essai")
    soiree.build(projet, materiel.build(projet))
    with Session(engine) as session:
        session.add(Project(name="Défaut"))
        session.commit()
        assert import_project(session, projet.zip()).warnings == []

        def lancer(essai):
            async def tout():
                s = Soiree(session)
                await s.ouvrir()
                await essai(s)
                audio.stop_all()
                await effects.stop_all()
                journaux = await asyncio.gather(*s.taches)
                # « Annulé » : un fondu repris par le geste suivant.
                return [e.error for j in journaux for e in j.steps if e.error not in (None, "annulé")]

            return asyncio.run(tout())

        yield lancer
    oublier()


pause = asyncio.sleep
LONG = 0.3  # le temps que tout fondu finisse


def test_tout_eteindre_gagne_toujours(jouer):
    """Pendant la préparation du son, pendant son fondu, et quoi qu'on touche ensuite."""

    async def essai(s):
        for attente in (0, 0.01, 0.04, 0.07, 0.1, LONG):
            s.musique("a")
            s.toucher("Danse")
            await pause(attente)
            s.toucher("Tout éteindre")
            await pause(0.01)
            s.toucher("Volume", v=0.9)  # un geste sur le volume n'y retient pas la musique
            s.toucher("Annonce")
            await pause(LONG)
            assert s.joue() is None and audio.status(soiree.GROUPE) == "stopped", attente
            assert set(s.niveaux()) == {0} and not effects._running, attente
            assert s.etat("en_cours") is None
            await s.toucher("Annonce")
        s.musique("b")
        await pause(LONG)
        assert s.joue() == ("b.flac", 0.9)

    assert jouer(essai) == []


def test_annonce_et_volume(jouer):
    async def essai(s):
        s.musique("a")
        await pause(LONG)
        assert s.joue() == ("a.flac", 0.7)
        s.toucher("Annonce")
        await pause(LONG)
        assert s.joue() == ("a.flac", 0.14)
        s.musique("b")
        await pause(LONG)
        assert s.joue() == ("b.flac", 0.14)
        s.toucher("Volume", v=0.5)
        await pause(LONG)
        assert s.joue() == ("b.flac", 0.1)
        s.toucher("Annonce")
        await pause(LONG)
        assert s.joue() == ("b.flac", 0.5)
        s.toucher("Annonce")
        s.toucher("Annonce")
        await pause(LONG)
        assert s.joue() == ("b.flac", 0.5)
        # Annonce touchée pendant que la musique suivante se prépare.
        s.musique("c")
        await pause(0.01)
        s.toucher("Annonce")
        await pause(LONG)
        assert s.joue() == ("c.flac", 0.1)

    assert jouer(essai) == []


def test_la_derniere_musique_touchee_joue(jouer):
    async def essai(s):
        s.musique("a")
        await pause(LONG)
        lecture = audio.playback_of(soiree.GROUPE)
        s.musique("a")  # elle joue déjà : pas de retour au début
        await pause(LONG)
        assert audio.playback_of(soiree.GROUPE) is lecture
        s.musique("b")
        s.musique("a")  # un regret : b ne vient pas
        await pause(LONG)
        assert audio.playback_of(soiree.GROUPE) is lecture
        for nom in "bcd":
            s.musique(nom)
        await pause(LONG)
        assert s.joue()[0] == "d.flac"
        s.musique("illisible")
        await pause(LONG)
        assert s.joue()[0] == "d.flac" and s.etat("en_cours")[0] == "d.flac"

    assert jouer(essai) == ["fichier illisible"]


def test_la_vague_reprend_la_memoire_sans_saut():
    params = {k: soiree.VAGUE[k] for k in ("lo", "hi", "period")} | {"spread": 1, "width": 1, "noise": None}
    assert [soiree._vague(i) for i in range(6)] == [round(effects.sample("sine", 0, i, 6, **params)) for i in range(6)]
