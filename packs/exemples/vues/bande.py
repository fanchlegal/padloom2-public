"""Un numéro calé sur sa musique : la séquence joue le son et mène toute la lumière."""

from .. import sons
from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Spectacle sur bande"
RESUME = "Une musique qui mène toute la lumière."

GRIS, NOIR, GO, STOP = "#2a2a3a", "#111111", "#16a34a", "#dc2626"
VOLUME = 90

# Les six projecteurs vont par paires, des bords vers le centre.
PAIRES = {"Bords": (1, 6), "Milieu": (2, 5), "Centre": (3, 4)}
ANGLES = (35, 15, 0, 0, -15, -35)

ROUGE, ORANGE, AMBRE, VERT, CYAN = ("Rouge", "#ff1414"), ("Orange", "#ff5a00"), ("Ambre", "#ff961e"), ("Vert", "#14ff78"), ("Cyan", "#00c8ff")
BLEU, VIOLET, FUCHSIA, ROSE = ("Bleu", "#1e3cff"), ("Violet", "#7800ff"), ("Fuchsia", "#ff00c8"), ("Rose", "#ff2878")
# À quelle seconde de la musique, en combien de temps, vers quelles couleurs : bords, milieu, centre.
COULEURS = [
    (0, 1, (ROSE, ORANGE, AMBRE)),
    (6, 3, (ORANGE, AMBRE, ROSE)),
    (sons.ROUTE, 2, (BLEU, CYAN, VERT)),
    (sons.ROUTE + 4, 2, (CYAN, VERT, BLEU)),
    (sons.ROUTE + 8, 2, (VERT, BLEU, CYAN)),
    (sons.ROUTE + 12, 2, (VIOLET, CYAN, BLEU)),
    (sons.FETE, 0.5, (FUCHSIA, VIOLET, ORANGE)),
    (sons.FETE + 4, 0.5, (ORANGE, FUCHSIA, CYAN)),
    (sons.FETE + 8, 0.5, (CYAN, ROUGE, FUCHSIA)),
    (sons.FETE + 12, 0.5, (ROUGE, AMBRE, VIOLET)),
    (sons.RETOUR, 3, (VIOLET, BLEU, CYAN)),
    (sons.RETOUR + 6, 5, (BLEU, VIOLET, ROSE)),
]
# Les parties de la musique : en répétition, chaque pad reprend le numéro à cet endroit.
PARTIES = [
    ("Aube", "#db2777", 0), ("Route", "#0891b2", sons.ROUTE), ("Fête", "#ea580c", sons.FETE),
    ("Retour", "#4338ca", sons.RETOUR),
]
REPRENDRE = """await pl.sequence.stop(pl.entity("sequence", "Attente")["id"])
await pl.sequence.play(pl.entity("sequence", "Le voyage")["id"], from_pos={debut})
"""
# À l'ouverture : le fader montre le volume auquel la musique partira.
SCRIPT = """if pl.audio.status("Bande") == "stopped":
    await pl.widget(pl.widget_id({fader})).value({volume})
"""


def _rgb(couleur: str) -> list[dict]:
    return [
        {"role": role, "source": "fixed", "value": int(couleur[at : at + 2], 16)}
        for role, at in (("red", 1), ("green", 3), ("blue", 5))
    ]


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    musique = projet.sound("exemples/musiques/voyage.flac", sons.voyage())
    pars = [materiel.par(n) for n in range(1, 7)]

    for i, (par, angle) in enumerate(zip(pars, ANGLES)):
        vue.widget("beam", 2 * i, 0, 2, 4, label=f"Par {i + 1}", fixture_id=par, angle=angle)

    def couleurs(paire: str, rang: int, cues: list) -> list[tuple]:
        ids = [materiel.par(n) for n in PAIRES[paire]]
        # Sans fondu réglé, un bloc de lumière prend sa propre durée : on l'étire dans la timeline.
        return [
            (at, duree, teintes[rang][0], "dmx_roles", {"fixture_ids": ids, "roles": _rgb(teintes[rang][1]), "fade": None})
            for at, duree, teintes in cues
        ]

    faces = [materiel.id("Face jardin"), materiel.id("Face cour")]

    def niveau(at: float, duree: float, nom: str, valeur: int, ids: list[int] = pars) -> tuple:
        roles = [{"role": "dimmer", "source": "fixed", "value": valeur}]
        return at, duree, nom, "dmx_roles", {"fixture_ids": ids, "roles": roles, "fade": None}

    def effet(at: float, duree: float, nom: str, **reglages) -> tuple:
        return at, duree, nom, "effect_fixtures", {
            "name": "bande", "fixture_ids": pars, "role": "dimmer", "at_end": "keep", **reglages,
        }

    # Posé avant la séquence, qui appuie dessus comme le ferait un doigt.
    eclat = vue.widget(
        "pad", 8, 7, 2, 1,
        Bloc("effect_fixtures", {
            "name": "éclat", "shape": "square", "fixture_ids": pars, "role": "dimmer",
            "lo": 30, "hi": 255, "period": 0.25, "spread": 100, "duration": 0.75, "at_end": "restore",
        }),
        label="Éclat", color="#ca8a04",
    )
    son = {"file": musique, "channel": "Bande", "mode": "exclusive", "start_at": 0, "volume": VOLUME}
    numero = projet.sequence("Le voyage", {
        "Musique": [(0, 60, "Le voyage", "audio_output", son)],
        "Intensité": [
            niveau(0, 4, "Monte", 150),
            niveau(sons.ROUTE, 2, "Plein", 210),
            *(
                (at + 3, 0.75, "Éclat", "trigger_widget", {"widget_id": eclat.id, "v": None})
                for at in range(sons.ROUTE, sons.FETE, 4)
            ),
            effet(sons.FETE, 7.8, "Chenillard", shape="chase", lo=90, hi=255, period=3, width=3),
            effet(sons.FETE + 8, 7.8, "Vague", shape="sine", lo=70, hi=255, period=2, spread=100),
            niveau(sons.RETOUR, 4, "Descend", 130),
            niveau(sons.FIN, 4, "Noir", 0),
        ],
        # L'artiste : à chaque partie, un niveau, pour qu'une reprise en répétition le retrouve.
        "Face": [
            niveau(0, 6, "Devine", 40, faces), niveau(sons.ROUTE, 3, "Éclaire", 150, faces),
            niveau(sons.FETE, 1, "Plein feu", 220, faces), niveau(sons.RETOUR, 4, "Baisse", 90, faces),
            niveau(sons.FIN + 1, 3, "Noir", 0, faces),
        ],
        **{paire: couleurs(paire, rang, COULEURS) for rang, paire in enumerate(PAIRES)},
    })
    lent = [(0, 8, (BLEU, VIOLET, ROSE)), (10, 8, (VIOLET, ROSE, BLEU)), (20, 10, (ROSE, BLEU, VIOLET))]
    attente = projet.sequence("Attente", {
        "Intensité": [niveau(0, 3, "Veilleuse", 90)],
        **{paire: couleurs(paire, rang, lent) for rang, paire in enumerate(PAIRES)},
    })

    vue.widget("seqmonitor", 0, 4, 12, 2, label="Le voyage", sequence_id=numero)

    volume = vue.widget(
        "slider", 10, 7, 1, 2, Bloc("audio_set_volume", {"channel": "Bande", "source": "v", "fade": 0}), label="Musique",
    )
    vue.widget("slider", 11, 7, 1, 2, Bloc("grand_master", {"source": "v", "level": 100}), label="Général")
    vue.archive.init_script = SCRIPT.format(fader=volume.local_no, volume=VOLUME / 100)
    fader = Bloc("trigger_widget", {"widget_id": volume.id, "v": VOLUME / 100})

    # Ce qu'une autre vue aurait laissé allumé, et que la séquence ne touche pas.
    autres = ("Douche", "Contre jardin", "Contre cour", "Lyre")
    place_nette = Bloc("recall_scene", {
        "scene_id": materiel.memoire_partielle("Bande : place nette", {nom: {"dimmer": 0} for nom in autres}), "fade": 2,
    })

    # La lumière d'attente viendrait sinon s'écrire par-dessus celle du numéro.
    lancer = Bloc("stop_sequence", {"sequence_id": attente}, {
        "default": [Bloc("play_sequence", {"sequence_id": numero, "loop": False}, {"default": [fader]})],
    })
    vue.widget(
        "seqpad", 0, 6, 2, 1, Bloc("play_sequence", {"sequence_id": attente, "loop": True}), place_nette,
        label="Attente", sequence_id=attente, color="#7c3aed", color_playing="#7c3aed",
    )
    for i, (nom, couleur, debut) in enumerate(PARTIES, start=1):
        vue.widget(
            "pad", 2 * i, 6, 2, 1, Bloc("script", {"code": REPRENDRE.format(debut=debut)}, {"default": [fader]}), place_nette,
            label=nom, color=couleur,
        )
    blanc = {"dimmer": 255, "red": 255, "green": 235, "blue": 200}
    saluts = materiel.memoire_partielle("Bande : saluts", {
        **{f"Par {n}": blanc for n in range(1, 7)}, "Face jardin": {"dimmer": 255}, "Face cour": {"dimmer": 255},
    })
    vue.widget("pad", 10, 6, 2, 1, Bloc("recall_scene", {"scene_id": saluts, "fade": 1}), label="Saluts", color="#d97706")

    vue.widget("seqpad", 0, 7, 4, 2, lancer, place_nette, label="LANCER", sequence_id=numero, color=GO, color_playing=GO)
    vue.widget("pad", 4, 7, 2, 1, Bloc("pause_sequence", {"sequence_id": numero}), label="Pause", color=GRIS)
    vue.widget("pad", 4, 8, 2, 1, Bloc("resume_sequence", {"sequence_id": numero}), label="Reprendre", color=GRIS)
    # STOP garde le plateau éclairé, à un niveau égal même en plein chenillard : l'artiste n'est jamais dans le noir.
    eclaire = Bloc("dmx_roles", {
        "fixture_ids": pars + faces, "roles": [{"role": "dimmer", "source": "fixed", "value": 170}], "fade": 1,
    })
    vue.widget(
        "pad", 6, 7, 2, 2,
        Bloc("audio_stop", {"channel": "Bande", "fade": 1.5}, {
            "default": [Bloc("stop_all_sequences", {}, {"default": [eclaire]})],
        }),
        label="STOP", color=STOP,
    )
    noir = materiel.memoire("Bande : noir")
    vue.widget(
        "pad", 8, 8, 2, 1,
        Bloc("stop_all_sequences", {}, {"default": [Bloc("recall_scene", {"scene_id": noir, "fade": 1})]}),
        label="NOIR", color=NOIR,
    )
    return vue
