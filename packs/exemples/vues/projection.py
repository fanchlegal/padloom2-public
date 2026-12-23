"""Un conte devant un écran : ce que voit le public en grand, les tableaux dessous, les surtitres à côté."""

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Projection"
RESUME = "Images, vidéos et surtitres devant le public."

GRIS, SOMBRE, NOIR, GO = "#2a2a3a", "#1e293b", "#111111", "#16a34a"

# Un surtitre par paragraphe ; le tiret seul est un silence, rien ne s'affiche.
CHANT = """La lampe est basse, le quai s'endort.

Une voile attend qu'on la nomme.

J'ai mis ma vie dans un sac de toile
et le sac au fond du bateau.

-

Tourne la mer, tourne la mer,
je ne compte plus les vagues.

Là-bas quelqu'un tient une lumière.

Est-ce pour moi qu'elle s'allume ?

Terre."""
# Où commence chaque partie du chant.
PARTIES = [("Couplet 1", 1), ("Refrain", 5), ("Couplet 2", 6)]

# Les tableaux du conte : la couleur du pad, le bloc, le fichier, le fondu.
TABLEAUX = [
    ("Affiche", "#d97706", "project_image", "image", "affiche.jpg", 2),
    ("Le port", "#4338ca", "project_image", "image", "port-la-nuit.jpg", 2),
    ("Le départ", "#db2777", "project_video", "video", "traversee.mp4", 2),
    ("La mer", "#0284c7", "project_video_loop", "video", "mer-en-boucle.mp4", 2),
    ("Le phare", "#b91c1c", "project_video_black", "video", "phare.mp4", 1),
    ("L'île", "#15803d", "project_image", "image", "ile.jpg", 3),
]

# À la première ouverture depuis le démarrage : l'affiche est à l'écran. Ensuite, on n'y touche plus.
SCRIPT = """if not pl.state.get("affiche", scope="view"):
    pl.state.set("affiche", True, scope="view")
    await pl.run_widget(pl.widget_id({affiche}), None, {{}})
"""


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    chant = projet.entity("surtitres", "Le chant de la traversée", texte=CHANT, taille=7, hauteur=94)

    # La page de l'écran elle-même : la vue se joue aussi sans vidéoprojecteur.
    vue.widget("web", 0, 0, 9, 5, label="Écran", url="/p/projection/ecran", refresh=0)

    vue.widget("surtitres", 9, 0, 3, 3, label="Surtitres")
    vue.widget("pad", 9, 3, 3, 2, Bloc("surtitle_next", {"liste": chant}), label="SUIVANT", color=GO)

    for i, (nom, couleur, bloc, champ, fichier, fondu) in enumerate(TABLEAUX):
        tableau = vue.widget(
            "pad", 2 * i, 5, 2, 2, Bloc(bloc, {champ: projet.media(fichier), "fade": fondu}), label=nom, color=couleur,
        )
        if i == 0:
            vue.archive.init_script = SCRIPT.format(affiche=tableau.local_no)

    for i, (nom, numero) in enumerate(PARTIES):
        vue.widget(
            "pad", 2 * i, 7, 2, 1, Bloc("surtitle_goto", {"liste": chant, "numero": numero}), label=nom, color="#0f766e",
        )
    vue.widget("pad", 0, 8, 2, 1, Bloc("surtitle_goto", {"liste": chant, "numero": 0}), label="Début", color=GRIS)
    vue.widget("pad", 2, 8, 2, 1, Bloc("surtitle_previous", {"liste": chant}), label="Précédent", color=GRIS)
    vue.widget("pad", 4, 8, 2, 1, Bloc("surtitle_clear"), label="Effacer", color=GRIS)

    bleu, ambre = (200, 30, 80, 255), (150, 255, 130, 40)
    memoires = [
        ("Conteur", materiel.memoire_partielle("Projection : conteur", {"Douche": {"dimmer": 255}})),
        ("Plateau", materiel.memoire_partielle("Projection : plateau", {
            nom: dict(zip(("dimmer", "red", "green", "blue"), couleur))
            for nom, couleur in (("Contre jardin", bleu), ("Contre cour", bleu), ("Par 1", ambre), ("Par 6", ambre))
        })),
    ]
    for col, (nom, memoire) in enumerate(memoires, start=6):
        vue.widget("slider", col, 7, 1, 2, Bloc("submaster", {"scene_id": memoire, "source": "v"}), label=nom)
    vue.widget("pad", 8, 7, 2, 2, Bloc("project_black", {"fade": 2}), label="Image noire", color=SOMBRE)
    # Les faders d'abord : la mémoire éteint ensuite ce qu'une autre vue aurait laissé allumé.
    eteindre = Bloc("recall_scene", {"scene_id": materiel.memoire("Projection : noir"), "fade": 1})
    for _, memoire in memoires:
        eteindre = Bloc("submaster", {"scene_id": memoire, "source": "fixed", "level": 0}, {"success": [eteindre]})
    vue.widget(
        "pad", 10, 7, 2, 2, Bloc("project_black", {"fade": 1}), Bloc("surtitle_clear"), eteindre,
        label="NOIR", color=NOIR,
    )
    return vue
