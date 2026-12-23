"""Les sons d'un spectacle : musiques, ambiances et bruitages, chacun dans son groupe, avec son fader."""

from .. import sons
from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Son"
RESUME = "Les musiques, les ambiances et les bruitages d'un spectacle."

GRIS, STOP, ANNONCE = "#2a2a3a", "#dc2626", "#d97706"
MUSIQUES = [
    ("Entrée public", "#7c3aed", "musiques/entree-public", sons.entree_public),
    ("Ouverture", "#db2777", "musiques/ouverture", sons.ouverture),
    ("Entracte", "#ea580c", "musiques/entracte", sons.entracte),
    ("Saluts", "#16a34a", "musiques/saluts", sons.saluts),
]
AMBIANCES = [
    ("Pluie", "#0891b2", "pluie", None),  # sans fabrique : rangé par la vue Théâtre
    ("Forêt", "#15803d", "foret", sons.foret),
    ("Mer", "#2563eb", "mer", sons.mer),
    ("Nuit", "#4338ca", "nuit", sons.nuit),
]
# Les bruitages, puis les deux sons qui font revenir le public.
BRUITAGES = [
    ("Tonnerre", "#475569", "tonnerre", sons.tonnerre),
    ("Porte", "#92400e", "porte", sons.porte),
    ("Téléphone", "#0f766e", "telephone", sons.telephone),
    ("Applaudissements", "#a21caf", "applaudissements", sons.applaudissements),
    ("Sonnette", "#ca8a04", "sonnette", sons.sonnette),
    ("Trois coups", "#9f1239", "trois-coups", None),
]
VOLUMES = {"Musiques": 80, "Ambiances": 60, "Bruitages": 90}

# À l'ouverture : les faders montrent le volume auquel les sons partiront, et tous les sons sont prêts.
SCRIPT = """for groupe, numero, volume in {faders}:
    if pl.audio.status(groupe) == "stopped":
        await pl.widget(pl.widget_id(numero)).value(volume / 100)
# Une annonce restée en cours : si plus rien ne joue elle est finie, sinon son pad le montre.
annonce = pl.widget_id({annonce})
if pl.state.get_widget_state(annonce, "annonce"):
    if pl.audio.status("Musiques") == pl.audio.status("Ambiances") == "stopped":
        pl.state.toggle_widget_state(annonce, "annonce")
    else:
        await pl.widget(annonce).color("{couleur_annonce}")
for fichier in {fichiers}:
    await pl.audio.preload(fichier)
"""


def build(projet: Projet, materiel: Materiel) -> Vue:
    fichiers = [f"exemples/{fichier}.flac" for _, _, fichier, _ in MUSIQUES + AMBIANCES + BRUITAGES]
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    for chemin, (_, _, _, fabrique) in zip(fichiers, MUSIQUES + AMBIANCES + BRUITAGES):
        if fabrique:
            projet.sound(chemin, fabrique())

    musique = {"channel": "Musiques"}
    vue.widget("spectrum", 0, 0, 8, 3, label="Spectre", columns=30, **musique)
    for col, groupe in enumerate(VOLUMES, start=8):
        vue.widget("meter", col, 0, 1, 3, label=groupe, channel=groupe, orientation="vertical")
    a_plat = []
    for row, (nom, bande) in enumerate((("Aigu", "high"), ("Médium", "mid"), ("Grave", "low"))):
        bouton = vue.widget("knob", 11, row, 1, 1, Bloc(f"audio_eq_{bande}", musique), label=nom)
        a_plat.append(Bloc("trigger_widget", {"widget_id": bouton.id, "v": 0.5}))
    faders = {
        groupe: vue.widget(
            "slider", col, 6, 1, 3, Bloc("audio_set_volume", {"channel": groupe, "source": "v", "fade": 0}),
            label=groupe,
        )
        for col, groupe in enumerate(VOLUMES)
    }

    depart = [(groupe, faders[groupe].local_no, volume) for groupe, volume in VOLUMES.items()]
    def fader(groupe: str, volume: int) -> Bloc:
        return Bloc("trigger_widget", {"widget_id": faders[groupe].id, "v": volume / 100})

    def vers(groupe: str, volume: int, fondu: float) -> Bloc:
        """Glisse le volume du groupe ; le fader rejoint la valeur à la fin."""
        data = {"channel": groupe, "source": "fixed", "volume": volume, "fade": fondu}
        return Bloc("audio_set_volume", data, {"default": [fader(groupe, volume)]})

    def arret(groupe: str, fondu: float, *suite: Bloc) -> Bloc:
        return Bloc("audio_stop", {"channel": groupe, "fade": fondu}, {"default": list(suite)} if suite else {})

    def une_fois_parti(*blocs: Bloc) -> dict[str, list[Bloc]]:
        """Le court délai laisse le son prendre le groupe, sinon c'est le précédent qui serait réglé."""
        return {"on_start": [Bloc("delay", {"seconds": 0.3}, {"default": list(blocs)})]}

    # Une musique chasse l'autre en fondu.
    volume = VOLUMES["Musiques"]
    for i, (nom, couleur, fichier, _) in enumerate(MUSIQUES):
        data = {**musique, "file": f"exemples/{fichier}.flac", "fade": 1.5, "start_at": 0, "volume": volume}
        lecture = Bloc("audio_crossfade", data, une_fois_parti(fader("Musiques", volume), *a_plat))
        vue.widget("pad", 2 * i, 3, 2, 1, lecture, label=nom, color=couleur)

    # Une ambiance tourne sans fin. Celle d'avant s'efface d'abord, puis le fader se place : après le départ du
    # son, il reprendrait la main sur un arrêt demandé aussitôt (BUG-134).
    volume = VOLUMES["Ambiances"]
    for i, (nom, couleur, fichier, _) in enumerate(AMBIANCES):
        data = {
            "file": f"exemples/{fichier}.flac", "channel": "Ambiances",
            "start_at": 0, "end_at": None, "plays": 0, "volume": volume, "fade": 3,
        }
        place = fader("Ambiances", volume)
        place.suite["default"] = [Bloc("audio_excerpt", data)]
        vue.widget("pad", 2 * i, 4, 2, 1, arret("Ambiances", 1, place), label=nom, color=couleur)

    # Les bruitages se superposent, et le fader les règle tous.
    volume = VOLUMES["Bruitages"]
    for i, (nom, couleur, fichier, _) in enumerate(BRUITAGES):
        data = {
            "file": f"exemples/{fichier}.flac", "channel": "Bruitages", "mode": "layer",
            "start_at": 0, "volume": volume,
        }
        lecture = Bloc("audio_output", data, une_fois_parti(fader("Bruitages", volume)))
        vue.widget("pad", 2 * i, 5 if i < 4 else 8, 2, 1, lecture, label=nom, color=couleur)

    vue.widget("audioplayer", 8, 3, 4, 3, label="Lecteur")

    # Le temps d'une annonce au micro : musique et ambiance passent dessous, et remontent au second appui.
    fonds = ("Musiques", "Ambiances")
    annonce = {
        "on": [Bloc("set_color", {"color": ANNONCE}), *(vers(g, 15, 1) for g in fonds)],
        "off": [Bloc("set_color", {"color": GRIS}), *(vers(g, VOLUMES[g], 2) for g in fonds)],
    }
    pad = vue.widget("pad", 3, 6, 2, 1, Bloc("toggle_state", {"key": "annonce"}, annonce), label="Annonce", color=GRIS)
    vue.archive.init_script = SCRIPT.format(
        faders=depart, fichiers=fichiers, annonce=pad.local_no, couleur_annonce=ANNONCE,
    )
    vue.widget("pad", 3, 7, 2, 1, arret("Musiques", 5), label="Fondu musique", color=GRIS)
    vue.widget("pad", 3, 8, 2, 1, arret("Ambiances", 5), label="Fondu ambiance", color=GRIS)
    vue.widget("pad", 5, 6, 3, 3, *(arret(groupe, 0.3) for groupe in VOLUMES), label="STOP", color=STOP)
    vue.widget("timer", 8, 6, 2, 2, label="Entracte", duration=15 * 60, countdown=True, auto_start=False)
    vue.widget("clock", 10, 6, 2, 2, label="Heure", show_seconds=True)
    return vue
