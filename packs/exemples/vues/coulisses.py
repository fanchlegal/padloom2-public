"""Le poste du régisseur plateau, sur une tablette à côté de la scène : il suit la pièce et ne lance rien."""

from ..materiel import Materiel
from ..projet import Projet, Vue
from . import theatre

TITRE = "Coulisses"
RESUME = "Le poste du régisseur plateau, à côté de la scène."

POSTES = ["Régie", "Jardin", "Cour"]
# Sept lignes : une de plus, et la liste défile.
CONTROLES = [
    "Issues dégagées", "Décor en place", "Accessoires en place", "Passages éclairés", "Signaux essayés",
    "Comédiens prêts", "Rideau fermé",
]


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)

    # Elle suit celle de « Théâtre », ses passages comme ses pads, et n'a pas de GO : rien ne part d'ici.
    [piece] = [
        w for v in projet.archive.views if v.name == theatre.TITRE for w in v.widgets if w.kind == "conduite_go"
    ]
    vue.widget("conduite", 0, 0, 5, 6, label="Suivi", source_widget_id=piece.id)

    # En face, le même widget nommé « Régie », dans la vue de la régie.
    vue.widget("messages", 0, 6, 5, 3, label="Plateau")

    # Le plateau de « Théâtre » : les faisceaux montrent la lumière en place, quel que soit l'écran qui la lance.
    for col, (nom, angle) in enumerate(theatre.PLATEAU, start=5):
        vue.widget("beam", col, 0, 1, 3, label=nom, fixture_id=materiel.id(nom), angle=angle)

    for i, poste in enumerate(POSTES):
        vue.widget("signal", 5, 3 + 2 * i, 3, 2, label=poste)

    vue.widget("chronometre", 8, 3, 2, 2, label="Durée")
    vue.widget("clock", 10, 3, 2, 1, label="Heure", show_seconds=True)
    vue.widget("timer", 10, 4, 2, 1, label="Entracte", duration=15 * 60, countdown=True, auto_start=False)
    # Une conduite sans pad plutôt qu'une liste à cocher : ses coches survivent à une page rechargée.
    vue.widget("conduite", 8, 5, 4, 4, label="Avant ouverture", passages=[
        {"id": f"c{i}", "pad": None, "text": texte, "note": ""} for i, texte in enumerate(CONTROLES, start=1)
    ])
    return vue
