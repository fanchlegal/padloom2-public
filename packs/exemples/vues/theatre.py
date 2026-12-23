"""Une pièce menée au GO : la conduite et la liaison avec les coulisses à gauche, le reste à droite."""

from .. import sons
from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Théâtre"
RESUME = "Une pièce menée au GO : conduite, lumières et sons."

GRIS, NOIR = "#2a2a3a", "#111111"
VOLUME = 60  # des ambiances

# De jardin à cour, avec l'angle de chaque faisceau.
PLATEAU = [
    ("Par 1", 30), ("Contre jardin", 18), ("Face jardin", 8), ("Douche", 0),
    ("Face cour", -8), ("Contre cour", -18), ("Par 6", -30),
]
# Par lumière : la couleur du pad, la montée et la descente, les faces, la douche, les contres, les latéraux.
LUMIERES = [
    ("Entrée public", "#d97706", 3, 3, 110, 0, (190, 255, 120, 40), (210, 255, 60, 90)),
    ("Salon", "#c2410c", 4, 2, 210, 120, (230, 255, 130, 40), (220, 255, 90, 20)),
    ("Nuit", "#2563eb", 3, 5, 60, 0, (255, 30, 80, 255), (240, 90, 30, 255)),
    ("Orage", "#7c3aed", 0.5, 1, 45, 0, (240, 0, 170, 255), (255, 120, 40, 255)),
    ("Monologue", "#0891b2", 2, 4, 0, 255, (130, 0, 120, 255), (110, 40, 40, 255)),
    ("Aube", "#db2777", 6, 6, 120, 60, (230, 255, 80, 130), (210, 255, 130, 40)),
]
BRUITAGES = [
    ("Trois coups", "#9f1239", "trois-coups"),
    ("Porte", "#92400e", "porte"),
    ("Téléphone", "#0f766e", "telephone"),
    ("Sonnette", "#a16207", "sonnette"),
]
# La pièce : le pad, un titre s'il faut le préciser, et ce qui lance la suite.
PASSAGES = [
    ("Sonnette", "Rappel du public", "Portes ouvertes"),
    ("Entrée public", "", "Salle complète"),
    ("NOIR", "Noir salle", "Comédiens en place"),
    ("Trois coups", "", "Après le troisième"),
    ("Salon", "", "Elle ouvre la fenêtre"),
    ("Pluie", "", "« Tu l'attends encore ? »"),
    ("Téléphone", "", "Il raccroche"),
    ("Nuit", "", "« Écoute. »"),
    ("Orage", "", "Elle court à la porte"),
    ("Porte", "", "Il reste seul"),
    ("Monologue", "", "« … et plus rien. »"),
    ("Fondu son", "La pluie cesse", "Il ouvre les volets"),
    ("Aube", "", "Il souffle la bougie"),
    ("NOIR", "Noir final", "Trois secondes de noir"),
    ("Saluts", "", ""),
]

# À l'ouverture : le fader montre le volume auquel les ambiances partiront, et tous les sons sont prêts.
SCRIPT = """if pl.audio.status("Ambiances") == "stopped":
    await pl.widget(pl.widget_id({fader})).value({volume})
for fichier in {fichiers}:
    await pl.audio.preload(fichier)
"""


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    projet.sound("exemples/trois-coups.flac", sons.trois_coups())
    projet.sound("exemples/pluie.flac", sons.pluie())
    pads: dict[str, int] = {}  # libellé du pad -> son numéro dans la vue

    def fichier(nom: str) -> str:
        return f"exemples/{nom}.flac"

    def pad(col: int, row: int, label: str, color: str, *blocs: Bloc, h: int = 1):
        widget = vue.widget("pad", col, row, 2, h, *blocs, label=label, color=color)
        pads[label] = widget.local_no
        return widget

    for col, (nom, angle) in enumerate(PLATEAU, start=5):
        vue.widget("beam", col, 0, 1, 3, label=nom, fixture_id=materiel.id(nom), angle=angle)

    vue.widget("slider", 11, 3, 1, 3, Bloc("grand_master", {"source": "v", "level": 100}), label="Général")
    ambiance = vue.widget(
        "slider", 11, 6, 1, 3, Bloc("audio_set_volume", {"channel": "Ambiances", "source": "v", "fade": 0}),
        label="Ambiance",
    )

    def silence(fondu: float, *suite: Bloc) -> Bloc:
        return Bloc("audio_stop", {"channel": "Ambiances", "fade": fondu}, {"default": list(suite)})

    def ambiance_sans_fin(nom: str) -> Bloc:
        """Celle d'avant s'efface, le fader se place, puis le son monte."""
        # Le fader avant le son : placé après, il règle le volume, et reprendrait la main sur un NOIR (BUG-134).
        data = {
            "file": fichier(nom), "channel": "Ambiances", "start_at": 0, "end_at": None, "plays": 0,
            "volume": VOLUME, "fade": 3,
        }
        place = {"widget_id": ambiance.id, "v": VOLUME / 100}
        return silence(1, Bloc("trigger_widget", place, {"default": [Bloc("audio_excerpt", data)]}))

    def bruitage(nom: str) -> Bloc:
        return Bloc("audio_output", {
            "file": fichier(nom), "channel": "Bruitages", "mode": "exclusive", "start_at": 0, "volume": 90,
        })

    def lumiere(nom: str, montee: float, descente: float, *suite: Bloc, **niveaux) -> Bloc:
        data = {"scene_id": materiel.memoire(f"Théâtre : {nom}", **niveaux), "fade_up": montee, "fade_down": descente}
        return Bloc("recall_scene_up_down", data, {"success": list(suite)} if suite else {})

    # L'éclair et son tonnerre : aussi lancés par le pad « Orage ».
    lampes = [materiel.id(nom) for nom in ("Par 1", "Contre jardin", "Contre cour", "Par 6")]
    eclair = pad(
        9, 5, "Éclair", "#ca8a04", bruitage("tonnerre"),
        Bloc("effect_fixtures", {
            "name": "éclair", "shape": "random", "fixture_ids": lampes, "role": "dimmer",
            "lo": 0, "hi": 255, "period": 0.12, "duration": 1.4, "at_end": "restore",
        }),
    )
    en_plus = {
        "Entrée public": ([ambiance_sans_fin("musiques/entree-public")], []),
        "Orage": ([], [Bloc("trigger_widget", {"widget_id": eclair.id})]),
    }
    for i, (nom, couleur, montee, descente, face, douche, contre, lateral) in enumerate(LUMIERES):
        avec, ensuite = en_plus.get(nom, ([], []))
        rappel = lumiere(
            nom.lower(), montee, descente, *ensuite, face_jardin=face, face_cour=face, douche=douche,
            contre_jardin=contre, contre_cour=contre, par_1=lateral, par_6=lateral,
        )
        pad(5 + 2 * (i % 3), 3 + i // 3, nom, couleur, rappel, *avec)

    (coups, porte, telephone, sonnette) = BRUITAGES
    for col, row, (nom, couleur, son) in ((5, 5, coups), (7, 6, porte), (9, 6, telephone), (7, 8, sonnette)):
        pad(col, row, nom, couleur, bruitage(son))
    pad(7, 5, "Pluie", "#0e7490", ambiance_sans_fin("pluie"))
    pad(5, 6, "Fondu son", GRIS, silence(4))

    vue.widget("chronometre", 5, 7, 2, 2, label="Durée")
    blanc, or_ = (255, 255, 235, 200), (255, 255, 170, 40)
    saluts = Bloc("audio_crossfade", {
        "file": fichier("musiques/saluts"), "channel": "Ambiances", "fade": 0.5, "start_at": 0, "volume": VOLUME,
    })
    pad(
        7, 7, "Saluts", "#16a34a", saluts,
        lumiere(
            "saluts", 0.5, 0.5, face_jardin=255, face_cour=255, douche=255,
            contre_jardin=blanc, contre_cour=blanc, par_1=or_, par_6=or_,
        ),
    )
    # Deux branches sous le même déclencheur : lumière et ambiance s'éteignent ensemble.
    pad(9, 7, "NOIR", NOIR, lumiere("noir", 0, 2), silence(2), h=2)

    # Les coulisses : un téléphone au poste « Plateau », et la vue « Coulisses » pour les messages.
    vue.widget("signal", 0, 5, 5, 2, label="Plateau")
    vue.widget("messages", 0, 7, 5, 2, label="Régie")

    vue.widget("conduite_go", 0, 0, 5, 5, label="Conduite", passages=[
        {"id": f"p{i}", "pad": pads[nom], "text": titre, "note": suite}
        for i, (nom, titre, suite) in enumerate(PASSAGES, start=1)
    ])
    noms = [son for _, _, son in BRUITAGES] + ["musiques/entree-public", "pluie", "tonnerre", "musiques/saluts"]
    vue.archive.init_script = SCRIPT.format(
        fader=ambiance.local_no, volume=VOLUME / 100, fichiers=[fichier(nom) for nom in noms]
    )
    return vue
