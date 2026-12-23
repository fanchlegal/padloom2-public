"""Un contrôleur à pads : 8 × 8 pads, une colonne de boutons et neuf faders, chaque fader sous ce qu'il règle.

En haut, trois rangées : ambiances de lumière, effets, bruitages. En dessous, une colonne par groupe de sons, puis une par
projecteur : ses cinq couleurs, et son fader. La dernière colonne agit sur toute la rangée.
"""

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Contrôleur à pads"
RESUME = "Lumières, effets et sons sur une grille de pads et neuf faders."

GRIS, NOIR, STOP, ANNONCE = "#3a3a4e", "#111111", "#dc2626", "#d97706"
EFFET, BRUITAGE, MUSIQUE, AMBIANCE = "#7c3aed", "#0d9488", "#16a34a", "#0284c7"

# Une rangée par couleur, de haut en bas : le pad et la lumière.
COULEURS = {
    "blanc": ("#ffe6bf", (255, 225, 175)),
    "ambre": ("#ff9d1e", (255, 130, 10)),
    "rouge": ("#ff2a2a", (255, 10, 10)),
    "fuchsia": ("#ff1ec0", (255, 0, 170)),
    "bleu": ("#2f55ff", (20, 50, 255)),
}
# Le pad, puis la couleur et le niveau des projecteurs, des bords vers le centre.
AMBIANCES = [
    ("Plein feu", "#d6b98c", ("blanc", "blanc", "blanc"), (100, 100, 100)),
    ("Doré", "#d97706", ("ambre", "ambre", "blanc"), (80, 90, 70)),
    ("Braise", "#dc2626", ("rouge", "rouge", "ambre"), (100, 70, 50)),
    ("Fête", "#ea580c", ("fuchsia", "ambre", "bleu"), (100, 100, 100)),
    ("Cabaret", "#db2777", ("rouge", "fuchsia", "blanc"), (90, 80, 70)),
    ("Rêve", "#a21caf", ("bleu", "fuchsia", "fuchsia"), (70, 50, 40)),
    ("Néon", "#4f46e5", ("fuchsia", "bleu", "bleu"), (100, 100, 100)),
    ("Lune", "#1d4ed8", ("bleu", "bleu", "blanc"), (60, 30, 20)),
]
# Le nom, la forme de l'effet, et l'ordre des projecteurs s'il n'est pas de jardin à cour.
EFFETS = [
    ("Vague", {"shape": "sine", "lo": 30, "hi": 255, "period": 3, "spread": 100}, None),
    ("Éventail", {"shape": "triangle", "lo": 0, "hi": 255, "period": 2, "spread": 50}, (3, 4, 2, 5, 1, 6)),
    ("Chenillard", {"shape": "chase", "lo": 15, "hi": 255, "period": 1.8, "width": 1}, None),
    ("Balayage", {"shape": "chase", "lo": 40, "hi": 255, "period": 4, "width": 3}, (6, 5, 4, 3, 2, 1)),
    ("Battement", {"shape": "sine", "lo": 60, "hi": 255, "period": 1, "spread": 0}, None),
    ("Scintille", {"shape": "random", "lo": 40, "hi": 255, "period": 0.4}, None),
    ("Strobe", {"shape": "square", "lo": 0, "hi": 255, "period": 0.2, "spread": 0}, None),
    ("Flash", {"shape": "square", "lo": 0, "hi": 255, "period": 0.25, "spread": 0, "duration": 0.75}, None),
]
MUSIQUES = [
    ("Entrée", "musiques/entree-public"), ("Ouverture", "musiques/ouverture"), ("Entracte", "musiques/entracte"),
    ("Saluts", "musiques/saluts"),
]
SONS_SANS_FIN = [("Pluie", "pluie"), ("Forêt", "foret"), ("Mer", "mer"), ("Nuit", "nuit")]
BRUITAGES = [
    ("Trois coups", "trois-coups"), ("Sonnette", "sonnette"), ("Téléphone", "telephone"), ("Porte", "porte"),
    ("Bravos", "applaudissements"), ("Tonnerre", "tonnerre"),
]
VOLUMES = {"Musiques": 80, "Ambiances": 60}
FADERS = ["Musique", "Ambiance", *(f"Par {n}" for n in range(1, 7)), "Général"]
FADERS_PAR = range(3, 9)  # leurs numéros dans la vue

# À l'ouverture : les faders là où on les avait laissés, ceux d'un groupe muet au volume de départ, et tous
# les sons sont prêts.
SCRIPT = """for numero, groupe, depart in {faders}:
    fader = pl.widget_id(numero)
    if groupe and pl.audio.status(groupe) == "stopped":
        pl.state.set("fader_value", depart, scope="widget", scope_id=fader)
    await pl.widget(fader).value(pl.state.get("fader_value", depart, scope="widget", scope_id=fader))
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

VOYANTS = """# Ce qui est en place reste allumé, le reste passe en veilleuse : à l'écran et sur le contrôleur.
for numero in {veilleuse}:
    await pl.call_local(numero, "veilleuse")
for numero in {allumes}:
    await pl.call_local(numero, "allumer")
"""

NIVEAUX = """# Les faders se placent là où la mémoire amène les projecteurs.
for numero, niveau in {niveaux}:
    fader = pl.widget_id(numero)
    pl.state.set("fader_value", niveau, scope="widget", scope_id=fader)
    await pl.widget(fader).value(niveau)
"""

MONTER = """# Un projecteur à zéro monte à fond : une couleur touchée se voit toujours.
for numero in {faders}:
    fader = pl.widget_id(numero)
    if not pl.state.get("fader_value", 0, scope="widget", scope_id=fader):
        await pl.widget(fader).value(1)
        await pl.widget(fader).trigger(v=1)
"""


def _numero(col: int, row: int) -> int:
    """Le numéro d'un pad dans la vue : les neuf faders d'abord, puis les pads, rangée par rangée."""
    return len(FADERS) + 9 * row + col + 1


def _veilleuse(couleur: str) -> str:
    return "#" + "".join(f"{int(couleur[at : at + 2], 16) * 32 // 100:02x}" for at in (1, 3, 5))


def _script(code: str, **valeurs) -> Bloc:
    return Bloc("script", {"code": code.format(**valeurs)})


def build(projet: Projet, materiel: Materiel) -> Vue:
    # Un pad fait trois cases sur deux : neuf colonnes tiennent en largeur, huit rangées et les faders en hauteur.
    vue = projet.vue(TITRE, RESUME, cols=27, rows=20, cell=26)
    pars = [materiel.par(n) for n in range(1, 7)]

    def fader(col: int, *blocs: Bloc):
        return vue.widget("slider", 3 * col, 16, 3, 4, *blocs, label=FADERS[col])

    def doux(bloc: Bloc) -> Bloc:
        """Une ambiance déplace ces faders : celui du contrôleur doit d'abord les rejoindre."""
        return Bloc("soft_takeover", {}, {"passed": [bloc]})

    volumes = {
        groupe: fader(col, doux(Bloc("audio_set_volume", {"channel": groupe, "source": "v", "fade": 0})))
        for col, groupe in enumerate(VOLUMES)
    }
    for col, par in enumerate(pars, start=2):
        fader(col, doux(Bloc("dmx_roles", {
            "fixture_ids": [par], "roles": [{"role": "dimmer", "source": "v"}], "fade": 0,
        })))
    fader(8, doux(Bloc("grand_master", {"source": "v", "level": 100})))

    def pad(col: int, row: int, label: str, color: str, *blocs: Bloc, voyant: bool = False) -> None:
        entrees = {
            nom: [Bloc("set_color_led", {"color": teinte, "widget_id": ""})]
            for nom, teinte in (("allumer", color), ("veilleuse", _veilleuse(color)))
        }
        widget = vue.widget(
            "pad", 3 * col, 2 * row, 3, 2, *blocs, entrees=entrees if voyant else None, label=label, color=color,
        )
        assert widget.local_no == _numero(col, row)

    def fichier(nom: str) -> str:
        return f"exemples/{nom}.flac"

    rangee_effets = [_numero(col, 1) for col in range(8)]
    arret_effet = {"name": "projecteurs", "at_end": "restore"}

    def voyant_effet(*allumes: int) -> Bloc:
        """Sans effet en cours, toute la rangée est allumée."""
        veilleuse = [n for n in rangee_effets if allumes and n not in allumes]
        return _script(VOYANTS, veilleuse=veilleuse, allumes=list(allumes) or rangee_effets)

    def voyants_couleur(choix: dict[int, int]) -> Bloc:
        """`choix` : par numéro de projecteur, la rangée de sa couleur."""
        return _script(
            VOYANTS,
            veilleuse=[_numero(n + 1, 3 + r) for n, rang in choix.items() for r in range(5) if r != rang],
            allumes=[_numero(n + 1, 3 + rang) for n, rang in choix.items()],
        )

    # Rangée 1 : les ambiances de lumière.
    noms = list(COULEURS)
    for col, (nom, couleur, teintes, niveaux) in enumerate(AMBIANCES):
        miroir = [(teintes[i], niveaux[i]) for i in (0, 1, 2, 2, 1, 0)]
        memoire = materiel.memoire_partielle(f"Pads : {nom}", {
            f"Par {n}": {"dimmer": round(niveau * 2.55), **dict(zip(("red", "green", "blue"), COULEURS[teinte][1]))}
            for n, (teinte, niveau) in enumerate(miroir, start=1)
        })
        pad(
            col, 0, nom, couleur, Bloc("recall_scene", {"scene_id": memoire, "fade": 1.5}),
            voyants_couleur({n: noms.index(teinte) for n, (teinte, _) in enumerate(miroir, start=1)}),
            voyant_effet(),
            _script(NIVEAUX, niveaux=[(f, niveau / 100) for f, (_, niveau) in zip(FADERS_PAR, miroir)]),
        )
    # Tout ce qu'une autre vue aurait laissé allumé s'éteint aussi ; les couleurs restent en place.
    noir = materiel.memoire_partielle("Pads : noir", {
        nom: {"dimmer": 0} for nom in (*materiel.projecteurs, *materiel.pars, "Lyre")
    })
    pad(
        8, 0, "NOIR", NOIR,
        Bloc("effect_stop", arret_effet, {"default": [Bloc("recall_scene", {"scene_id": noir, "fade": 1})]}),
        voyant_effet(), _script(NIVEAUX, niveaux=[(f, 0) for f in FADERS_PAR]),
    )

    # Rangée 2 : les effets. Un seul nom : lancer un effet remplace le précédent.
    for col, (nom, forme, ordre) in enumerate(EFFETS):
        ids = [materiel.par(n) for n in ordre] if ordre else pars
        bref = "duration" in forme
        pad(
            col, 1, nom, EFFET,
            Bloc("effect_fixtures", {**arret_effet, "fixture_ids": ids, "role": "dimmer", "duration": 0, **forme}),
            voyant_effet() if bref else voyant_effet(_numero(col, 1)), voyant=True,
        )
    pad(8, 1, "STOP effet", STOP, Bloc("effect_stop", arret_effet), voyant_effet())

    # Rangée 3 : les bruitages se superposent.
    for col, (nom, son) in enumerate(BRUITAGES):
        pad(col, 2, nom, BRUITAGE, Bloc("audio_output", {
            "file": fichier(son), "channel": "Bruitages", "mode": "layer", "start_at": 0, "volume": 90,
        }))
    eclair = {**arret_effet, "fixture_ids": pars, "role": "dimmer"}
    pad(
        6, 2, "Éclair", BRUITAGE,
        Bloc("effect_fixtures", {**eclair, "shape": "random", "lo": 0, "hi": 255, "period": 0.12, "duration": 1.4}),
        Bloc("trigger_widget", {"widget_id": vue.archive.widgets[-1].id}), voyant_effet(),
    )

    def niveau_son(groupe: str, volume: int) -> Bloc:
        return Bloc("trigger_widget", {"widget_id": volumes[groupe].id, "v": volume / 100})

    def vers(groupe: str, volume: int, fondu: float) -> Bloc:
        """Glisse le volume du groupe ; le fader rejoint la valeur à la fin."""
        data = {"channel": groupe, "source": "fixed", "volume": volume, "fade": fondu}
        return Bloc("audio_set_volume", data, {"default": [niveau_son(groupe, volume)]})

    def une_fois_parti(bloc: Bloc) -> dict[str, list[Bloc]]:
        """Le court délai laisse le son prendre le groupe, sinon c'est le précédent qui serait réglé."""
        return {"on_start": [Bloc("delay", {"seconds": 0.3}, {"default": [bloc]})]}

    def arret(groupe: str, fondu: float, *suite: Bloc) -> Bloc:
        return Bloc("audio_stop", {"channel": groupe, "fade": fondu}, {"default": list(suite)} if suite else {})

    # Le temps d'une annonce au micro : les sons passent dessous, et remontent au second appui.
    pad(7, 2, "Annonce", GRIS, Bloc("toggle_state", {"key": "annonce"}, {
        "on": [Bloc("set_color_led", {"color": ANNONCE, "widget_id": ""}), *(vers(g, 15, 1) for g in VOLUMES)],
        "off": [Bloc("set_color_led", {"color": GRIS, "widget_id": ""}), *(vers(g, v, 2) for g, v in VOLUMES.items())],
    }))
    pad(8, 2, "STOP son", STOP, *(arret(groupe, 0.3) for groupe in (*VOLUMES, "Bruitages")))

    # Les cinq rangées du bas : les sons à gauche, puis une colonne par projecteur, et toute la rangée d'un coup.
    for rang, (pad_couleur, lumiere) in enumerate(COULEURS.values()):
        row = 3 + rang
        if rang < 4:
            (musique, son), (ambiance, fond) = MUSIQUES[rang], SONS_SANS_FIN[rang]
            volume = VOLUMES["Musiques"]
            pad(0, row, musique, MUSIQUE, Bloc("audio_crossfade", {
                "channel": "Musiques", "file": fichier(son), "fade": 1.5, "start_at": 0, "volume": volume,
            }, une_fois_parti(niveau_son("Musiques", volume))))
            # Le fader se place avant le son : après, il reprendrait la main sur un arrêt demandé aussitôt (BUG-134).
            place = niveau_son("Ambiances", VOLUMES["Ambiances"])
            place.suite["default"] = [Bloc("audio_excerpt", {
                "file": fichier(fond), "channel": "Ambiances", "start_at": 0, "end_at": None, "plays": 0,
                "volume": VOLUMES["Ambiances"], "fade": 3,
            })]
            pad(1, row, ambiance, AMBIANCE, arret("Ambiances", 1, place))
        else:
            for col, groupe in enumerate(VOLUMES):
                pad(col, row, "Fondu", GRIS, arret(groupe, 5))

        def teinter(numeros: list[int]) -> list[Bloc]:
            roles = [
                {"role": role, "source": "fixed", "value": v} for role, v in zip(("red", "green", "blue"), lumiere)
            ]
            return [
                Bloc("dmx_roles", {"fixture_ids": [materiel.par(n) for n in numeros], "roles": roles, "fade": 0}, {
                    "success": [_script(MONTER, faders=[FADERS_PAR[n - 1] for n in numeros])],
                }),
                voyants_couleur({n: rang for n in numeros}),
            ]

        for n in range(1, 7):
            pad(n + 1, row, f"Par {n}", pad_couleur, *teinter([n]), voyant=True)
        pad(8, row, "Tous", pad_couleur, *teinter(list(range(1, 7))))

    sons = [son for _, son in MUSIQUES + SONS_SANS_FIN + BRUITAGES]
    departs = [(volumes[g].local_no, g, v / 100) for g, v in VOLUMES.items()] + [(f, None, 0) for f in FADERS_PAR]
    vue.archive.init_script = SCRIPT.format(
        faders=departs, fichiers=[fichier(son) for son in sons], annonce=_numero(7, 2), couleur_annonce=ANNONCE,
    )
    return vue
