"""Toute la lumière d'une soirée sur un téléphone tenu debout, au pouce."""

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Régie de poche"
RESUME = "La lumière d'une soirée sur un téléphone."

NOIR, GO = "#111111", "#16a34a"
BLANC, AMBRE, ROUGE, FUCHSIA = (255, 215, 160), (255, 120, 10), (255, 10, 30), (255, 0, 160)
VIOLET, BLEU, CYAN = (120, 0, 255), (20, 60, 255), (0, 190, 255)
# Le pad, les faces, puis (intensité, couleur) des projecteurs, des bords vers le centre.
AMBIANCES = [
    ("Accueil", "#d97706", 120, ((220, AMBRE), (180, AMBRE), (160, BLANC))),
    ("Discours", "#2563eb", 220, ((190, BLEU), (150, BLEU), (240, BLANC))),
    ("Cabaret", "#db2777", 90, ((255, FUCHSIA), (200, ROUGE), (230, ROUGE))),
    ("Duo", "#7c3aed", 60, ((230, VIOLET), (140, VIOLET), (240, AMBRE))),
    ("Danse", "#0891b2", 0, ((255, CYAN), (255, FUCHSIA), (255, FUCHSIA))),
    ("Saluts", "#c2410c", 255, ((255, AMBRE), (255, BLANC), (255, BLANC))),
]


def build(projet: Projet, materiel: Materiel) -> Vue:
    # Trois cases de 105 tiennent dans 375 pixels de large, sept dans 812 de haut.
    vue = projet.vue(TITRE, RESUME, cols=3, rows=7, cell=105)

    vue.widget("timer", 0, 0, 1, 1, label="Entracte", duration=15 * 60, countdown=True, auto_start=False)
    vue.widget("clock", 1, 0, 2, 1, label="Heure", show_seconds=True)
    for col, (numero, angle) in enumerate(((1, 15), (3, 0), (6, -15))):
        vue.widget("beam", col, 1, 1, 2, label=f"Par {numero}", fixture_id=materiel.par(numero), angle=angle)

    pads = []
    for i, (nom, couleur, face, projecteurs) in enumerate(AMBIANCES):
        niveaux = {f"par_{n}": (projecteurs[r][0], *projecteurs[r][1]) for n, r in zip(range(1, 7), (0, 1, 2, 2, 1, 0))}
        memoire = materiel.memoire(f"Poche : {nom}", face_jardin=face, face_cour=face, **niveaux)
        pads.append(vue.widget(
            "pad", i % 3, 3 + i // 3, 1, 1, Bloc("recall_scene", {"scene_id": memoire, "fade": 2}), label=nom, color=couleur,
        ))

    vue.widget("slider", 0, 5, 1, 2, Bloc("grand_master", {"source": "v", "level": 100}), label="Général")
    noir = materiel.memoire("Poche : noir")
    vue.widget("pad", 1, 5, 1, 2, Bloc("recall_scene", {"scene_id": noir, "fade": 1}), label="NOIR", color=NOIR)
    etapes = {str(i): [Bloc("trigger_widget", {"widget_id": pad.id})] for i, pad in enumerate(pads, start=1)}
    vue.widget(
        "pad", 2, 5, 1, 2, Bloc("next_step", {"name": "exemple-poche", "count": len(pads), "loop": "loop"}, etapes),
        label="GO", color=GO,
    )
    return vue
