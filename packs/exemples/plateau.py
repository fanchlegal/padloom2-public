"""Le plateau du simulateur lumière : les mêmes projecteurs, accrochés, et de quoi les éclairer.

Sa page *Direct* montre alors en 3D ce que joue n'importe quelle vue. Le document est celui du pack
`simu`, qui le valide à l'enregistrement ; ce pack ne l'importe pas.
"""

from .materiel import Materiel
from .projet import Projet

_LED, _BLANC = "led", (255, 215, 160)
# Nom, appareil, gélatine, ouverture, accroche, visée : jardin à gauche, le public devant (z positif), en mètres.
_ACCROCHE = [
    ("Face jardin", "pc", "103", 38, (-3.2, 4.3, 4.5), (-1.1, 1.1, -1.8)),
    ("Face cour", "pc", "103", 38, (3.2, 4.3, 4.5), (1.1, 1.1, -1.8)),
    ("Douche", "dec", "202", 26, (0, 4.6, -1.4), (0, 0, -1.7)),
    ("Contre jardin", _LED, "", 34, (-2.4, 4.4, -5.2), (-1.2, 0.6, -2)),
    ("Contre cour", _LED, "", 34, (2.4, 4.4, -5.2), (1.2, 0.6, -2)),
    ("Lyre", _LED, "", 16, (0, 4.5, -5.3), (0, 0.8, -1.6)),
    *((f"Par {n}", _LED, "", 22, (-3 + 1.2 * (n - 1), 4.2, -3.9), (-2.75 + 1.1 * (n - 1), 0, -2.3)) for n in range(1, 7)),
]
# Numéro : nature, nom, puis couleurs et mesures.
_OBJETS = {
    1: ("perso", "Chant", {"c1": "#b3202c", "c2": "#1d1d26"}),
    2: ("perso", "Guitare", {"c1": "#2f4a7a", "c2": "#22222a"}),
    3: ("perso", "Basse", {"c1": "#d8d4c8", "c2": "#2a2a33"}),
    4: ("perso", "Batterie", {"c1": "#3b3b46", "c2": "#1b1b20"}),
    5: ("cube", "Praticable", {"c1": "#2b2b31", "w": 2.2, "h": 0.4, "d": 1.4}),
    6: ("table", "Table", {"c1": "#d8d4c8"}),
    7: ("chaise", "Chaise jardin", {"c1": "#7c3f22"}),
    8: ("chaise", "Chaise cour", {"c1": "#7c3f22"}),
    9: ("chaise", "Siège", {"c1": "#1b1b20"}),
}
# Une mémoire par usage : ce qu'elle éclaire, et qui est où (x, y, z, angle, posture).
_MEMOIRES = [
    ("Groupe", {
        "face_jardin": 110, "face_cour": 110,
        "par_1": (255, 255, 0, 160), "par_2": (220, 120, 0, 255), "par_3": (230, *_BLANC),
        "par_4": (230, *_BLANC), "par_5": (220, 120, 0, 255), "par_6": (255, 255, 0, 160),
    }, {
        1: (-0.75, 0, -1.4, 10, "fete"), 2: (-2.3, 0, -1.9, 20, "debout"), 3: (2, 0, -1.9, -20, "debout"),
        4: (0, 0.4, -3.3, 0, "assis"), 5: (0, 0, -3.3, 0, None), 9: (0, 0.4, -3.3, 0, None),
    }),
    ("Comédiens", {
        "face_jardin": 210, "face_cour": 210, "contre_jardin": (140, 255, 150, 50), "contre_cour": (140, 255, 150, 50),
        "par_1": (90, 255, 130, 30), "par_6": (90, 255, 130, 30),
    }, {
        1: (-1.05, 0, -1.8, 60, "assis"), 2: (1.5, 0, -1.7, -50, "debout"),
        6: (-0.2, 0, -1.8, 0, None), 7: (-1.05, 0, -1.8, 60, None), 8: (0.7, 0, -1.8, -70, None),
    }),
    ("Conteur", {
        "douche": 220, "contre_jardin": (120, 40, 80, 255), "contre_cour": (120, 40, 80, 255),
    }, {1: (0, 0, -1.7, 0, "debout")}),
    ("Plateau nu", {"par_3": (120, *_BLANC), "par_4": (120, *_BLANC)}, {}),
]


def build(projet: Projet, materiel: Materiel) -> None:
    projecteurs = [
        {
            "id": i, "t": appareil, "n": nom, "fixture_id": materiel.id(nom), "ad": materiel.canal(nom),
            **dict(zip(("x", "y", "z"), accroche)), **dict(zip(("tx", "ty", "tz"), visee)),
            "a": ouverture, "g": gelatine, "rot": 0, "net": 30, "c": [0, 0, 0, 0],
        }
        for i, (nom, appareil, gelatine, ouverture, accroche, visee) in enumerate(_ACCROCHE, start=1)
    ]
    numeros = {p["n"].lower().replace(" ", "_"): str(p["id"]) for p in projecteurs}
    tableaux = []
    for i, (nom, niveaux, presents) in enumerate(_MEMOIRES, start=1):
        intensites = {numeros[p]: v if isinstance(v, int) else v[0] for p, v in niveaux.items()}
        tableaux.append({
            "id": f"t{i}", "n": nom, "v": "A", "fd": 2, "g": {}, "scene_id": materiel.memoire(nom, **niveaux),
            "lv": {p: v * 100 / 255 for p, v in intensites.items()},
            "co": {numeros[p]: "#%02x%02x%02x" % v[1:] for p, v in niveaux.items() if not isinstance(v, int)},
            "pl": {
                str(objet): {"x": x, "y": y, "z": z, "r": r, "on": 1, **({"p": posture} if posture else {})}
                for objet, (x, y, z, r, posture) in presents.items()
            },
        })
    projet.entity(
        "simu_show", "Exemples", v=2, nom="Exemples", W=8, D=6, H=4.6, sol="noir", fond="velours", haze=30,
        cam={"az": 0, "el": 4, "d": 11.5, "ty": 1.9}, fx=projecteurs, gu=[],
        it=[{"id": i, "t": t, "n": nom, **reste} for i, (t, nom, reste) in _OBJETS.items()], cues=tableaux,
    )
