"""Un concert joué à la main : le plateau en haut, la couleur et le choix des projecteurs, les morceaux, les faders."""

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Concert"
RESUME = "La lumière d'un groupe, jouée en direct."

GRIS, NOIR, GO, STOP, CHOIX, EFFET = "#2a2a3a", "#111111", "#16a34a", "#dc2626", "#7c3aed", "#4338ca"
COULEURS = [
    ("Rouge", "#ff1414"), ("Orange", "#ff5a00"), ("Ambre", "#ff961e"), ("Vert", "#14ff3c"), ("Cyan", "#00c8ff"),
    ("Bleu", "#1e3cff"), ("Violet", "#8c00ff"), ("Fuchsia", "#ff00c8"), ("Rose", "#ff2878"), ("Blanc", "#ffffff"),
]
# Par morceau : la couleur du pad, puis les couleurs du plateau, des bords vers le centre.
MORCEAUX = [
    ("Ouverture", "#7c3aed", ("#ff0096", "#6400ff", "#ff7800"), 255),
    ("Néon", "#0891b2", ("#00c8ff", "#ff00c8", "#00c8ff"), 255),
    ("Ballade", "#ea580c", ("#ff5a00", "#ff961e", "#ffb450"), 170),
    ("Orage", "#2563eb", ("#1e3cff", "#0050ff", "#ffffff"), 255),
    ("Braise", "#dc2626", ("#ff1414", "#ff1414", "#ff5a00"), 255),
    ("Rappel", "#db2777", ("#ffffff", "#ff2878", "#ffffff"), 255),
]

# À l'ouverture, tout le plateau est choisi : une couleur touchée agit tout de suite.
SCRIPT = 'await pl.run_widget(pl.widget("Tous").id, None, {})\n'


def _rgb(couleur: str) -> dict[str, int]:
    return {role: int(couleur[at : at + 2], 16) for role, at in (("red", 1), ("green", 3), ("blue", 5))}


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72, script=SCRIPT)
    pars = [materiel.par(i) for i in range(1, 7)]

    # Le plateau vu de la salle, chaque faisceau au-dessus du pad qui choisit son projecteur.
    for i, (par, angle) in enumerate(zip(pars, (35, 15, 0, 0, -15, -35))):
        vue.widget("beam", 2 * i, 0, 2, 3, label=f"Par {i + 1}", fixture_id=par, angle=angle)

    for col, (nom, couleur) in enumerate(COULEURS):
        vue.widget(
            "pad", col, 3, 1, 1,
            Bloc("dmx_roles", {
                "fixture_ids": [], "fade": 1,
                "roles": [{"role": r, "source": "fixed", "value": v} for r, v in _rgb(couleur).items()],
            }),
            label=nom, color=couleur,
        )

    premier = vue.prochain_no

    def choisir(ids: list[int], mode: str) -> Bloc:
        return Bloc("select_fixture", {"fixture_ids": ids, "mode": mode}, {
            "default": [Bloc("show_selection", {"first_pad": premier, "count": len(pars), "dim": 30})],
        })

    for i, par in enumerate(pars):
        vue.widget("pad", 2 * i, 4, 2, 1, choisir([par], "toggle"), label=f"Par {i + 1}", color=CHOIX)
    vue.widget("pad", 10, 3, 2, 1, choisir(pars, "replace"), label="Tous", color=GRIS)

    morceaux = []
    for i, (nom, pad, (bord, milieu, centre), niveau) in enumerate(MORCEAUX):
        memoire = materiel.memoire_partielle(f"Concert : {nom}", {
            f"Par {n}": {"dimmer": niveau, **_rgb(couleur)}
            for n, couleur in enumerate((bord, milieu, centre, centre, milieu, bord), start=1)
        })
        morceaux.append(vue.widget(
            "pad", 2 * i, 5, 2, 1, Bloc("recall_scene", {"scene_id": memoire, "fade": 2}), label=nom, color=pad,
        ))

    vue.widget(
        "slider", 0, 6, 1, 3,
        Bloc("dmx_roles", {"fixture_ids": [], "roles": [{"role": "dimmer", "source": "v"}], "fade": 0}),
        label="Sélection",
    )
    face = materiel.memoire_partielle("Concert : face", {p: {"dimmer": 255} for p in ("Face jardin", "Face cour")})
    lyre = materiel.memoire_partielle("Concert : lyre", {"Lyre": {"dimmer": 255, **_rgb("#ffffff")}})
    vue.widget("slider", 1, 6, 1, 3, Bloc("submaster", {"scene_id": face, "source": "v"}), label="Face")
    vue.widget("slider", 2, 6, 1, 3, Bloc("submaster", {"scene_id": lyre, "source": "v"}), label="Lyre")
    vue.widget(
        "xy", 3, 6, 3, 3,
        Bloc("dmx_roles", {
            "fixture_ids": [materiel.id("Lyre")],
            "roles": [{"role": "pan", "source": "x"}, {"role": "tilt", "source": "y"}], "fade": 0,
        }),
        label="Orienter la lyre",
    )

    # Un seul nom : lancer un effet remplace le précédent.
    effet = {"name": "concert", "fixture_ids": pars, "role": "dimmer", "duration": 0, "at_end": "restore"}
    effets = [
        ("Vague", {"shape": "sine", "lo": 30, "hi": 255, "period": 3, "spread": 100}),
        ("Chenillard", {"shape": "chase", "lo": 15, "hi": 255, "period": 1.8, "width": 1}),
        ("Scintille", {"shape": "random", "lo": 40, "hi": 255, "period": 0.4}),
    ]
    for row, (nom, reglages) in enumerate(effets, start=6):
        vue.widget("pad", 6, row, 2, 1, Bloc("effect_fixtures", {**effet, **reglages}), label=nom, color=EFFET)
    arret = {"name": "concert", "at_end": "restore"}
    vue.widget("pad", 8, 6, 1, 3, Bloc("effect_stop", arret), label="STOP effet", color=STOP)

    vue.widget("slider", 9, 6, 1, 3, Bloc("grand_master", {"source": "v", "level": 100}), label="Général")
    noir = materiel.memoire_partielle("Concert : noir", {f"Par {n}": {"dimmer": 0} for n in range(1, 7)})
    vue.widget(
        "pad", 10, 6, 2, 1,
        Bloc("effect_stop", arret, {"default": [Bloc("recall_scene", {"scene_id": noir, "fade": 1})]}),
        label="NOIR", color=NOIR,
    )
    etapes = {str(i): [Bloc("trigger_widget", {"widget_id": pad.id})] for i, pad in enumerate(morceaux, start=1)}
    vue.widget(
        "pad", 10, 7, 2, 2, Bloc("next_step", {"name": "exemple-concert", "count": len(morceaux), "loop": "loop"}, etapes),
        label="GO", color=GO,
    )
    return vue
