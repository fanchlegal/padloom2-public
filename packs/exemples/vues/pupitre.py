"""Le pupitre où l'on fait ses mémoires de lumière : le plateau en haut, les réglages au milieu, douze mémoires en bas.

Une mémoire enregistrée ici tient tout le plateau. *Enregistrer une mémoire* ne garde que les canaux touchés depuis la
fois d'avant : pour qu'ils le soient toujours tous, *Tout à zéro* les règle tous, et une mémoire enregistrée ou rappelée
passe par le mode aveugle, qui compte ses canaux comme touchés.
"""

from string import Template

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Pupitre lumière"
RESUME = "Créer ses mémoires de lumière : choisir, régler, préparer en aveugle, enregistrer."

GRIS, CHOIX = "#2a2a3a", "#7c3aed"
# De jardin à cour, avec l'angle du faisceau.
PLATEAU = [
    ("Face jardin", 25), ("Contre jardin", 15), ("Par 1", 25), ("Par 2", 12), ("Par 3", 0), ("Douche", 0),
    ("Lyre", 0), ("Par 4", 0), ("Par 5", -12), ("Par 6", -25), ("Contre cour", -15), ("Face cour", -25),
]
GROUPES = {
    "Tous": [nom for nom, _ in PLATEAU], "Faces": ["Face jardin", "Face cour"],
    "Contres": ["Contre jardin", "Contre cour"], "Pars": [f"Par {n}" for n in range(1, 7)],
}
COULEURS = [
    ("Blanc", "#ffffff"), ("Ambre", "#ff961e"), ("Rouge", "#ff1414"), ("Fuchsia", "#ff00c8"), ("Bleu", "#1e3cff"),
    ("Cyan", "#00c8ff"), ("Vert", "#14ff3c"),
]
MEMOIRES = 12
# Les premières sont déjà faites : par projecteur, son niveau et sa couleur. Un projecteur absent est éteint.
_CHAUD, _BLEU, _NUIT, _ROSE, _OR = "#ffb450", "#1e3cff", "#0a28c8", "#ff2896", "#ff780a"
DEPART = [
    {"Face jardin": 200, "Face cour": 200, "Contre jardin": (150, _CHAUD), "Contre cour": (150, _CHAUD),
     **{f"Par {n}": (170, _OR) for n in (1, 2, 5, 6)}, "Par 3": (200, _CHAUD), "Par 4": (200, _CHAUD)},
    {"Douche": 120, "Contre jardin": (220, _BLEU), "Contre cour": (220, _BLEU),
     **{f"Par {n}": (150, _NUIT) for n in range(1, 7)}},
    {"Face jardin": 90, "Face cour": 90, "Lyre": (255, "#ffffff"), "Contre jardin": (200, "#8c00ff"),
     "Contre cour": (200, "#8c00ff"), **{f"Par {n}": (230, _ROSE) for n in range(1, 7)}},
    {"Contre jardin": (255, "#ff1414"), "Contre cour": (255, "#ff1414"),
     **{f"Par {n}": (255, "#ff1414") for n in (1, 2, 5, 6)}, "Par 3": (180, "#ff5a00"), "Par 4": (180, "#ff5a00")},
    {"Lyre": (200, "#ffffff"), "Contre jardin": (180, "#00c8ff"), "Contre cour": (180, "#00c8ff"),
     **{f"Par {n}": (220, "#00c8ff") for n in range(1, 7)}},
    {"Face jardin": 60, "Face cour": 60, "Contre jardin": (160, "#14ff3c"), "Contre cour": (160, "#14ff3c"),
     **{f"Par {n}": (200, "#28dc50") for n in range(1, 7)}},
]

# Les widgets qu'un script désigne, dans l'ordre où ils sont posés : leur numéro dans la vue.
_ORDRE = [
    *(f"faisceau{i}" for i in range(len(PLATEAU))), *(f"choix{i}" for i in range(len(PLATEAU))), *GROUPES, "aucun",
    "enregistrer", "corriger", "aveugle", "appliquer", "annuler", "reperer", "zero",
    "intensite", "rouge", "vert", "bleu", "lyre", *(f"memoire{i}" for i in range(MEMOIRES)),
]
NUMEROS = {nom: numero for numero, nom in enumerate(_ORDRE, start=1)}

# À la première ouverture, tout part de zéro ; ensuite, la lumière et le travail en cours restent.
OUVERTURE = """await pl.wait(0.4)  # ouverte sur deux écrans à la fois : le temps que le second se relie
if not pl.state.get("pupitre-ouvert"):
    pl.state.clear(scope="view")
    pl.state.set("pupitre-ouvert", True)
    await pl.widget(pl.widget_id($zero)).trigger()
    await pl.widget(pl.widget_id($Tous)).trigger()
for numero in $faders:
    fader = pl.widget_id(numero)
    await pl.widget(fader).value(pl.state.get("fader_value", 0, scope="widget", scope_id=fader))
x, y = pl.state.get("lyre", (0.5, 0.5), scope="view")
await pl.call_local($lyre, "placer", x=x, y=y)
await pl.call_local($aucun, "montrer")
await pl.call_local($enregistrer, "voyants")
"""

VOYANTS = """# Ce qui est en cours s'éclaire ; parmi les mémoires, celle qui est en place.
arme, aveugle, repere, choisie = (
    pl.state.get(nom, scope="view") for nom in ("arme", "aveugle", "repere", "memoire")
)
for numero, allume, vif, repos in (
    ($enregistrer, arme, "#ef4444", "#7f1d1d"),
    ($aveugle, aveugle, "#a855f7", "#3b2a63"),
    ($appliquer, aveugle, "#16a34a", "$gris"),
    ($annuler, aveugle, "#d97706", "$gris"),
    ($reperer, repere, "#facc15", "$gris"),
):
    await pl.widget(pl.widget_id(numero)).color(vif if allume else repos)
for numero in $memoires:
    pad = pl.widget(pl.widget_id(numero))
    couleur = pad.style["color"]
    if numero != choisie and couleur != "$gris":
        couleur = "#" + "".join("%02x" % (int(couleur[i : i + 2], 16) * 45 // 100) for i in (1, 3, 5))
    await pad.color(couleur)
"""

CHOISIR = """# Après ENREGISTRER, ce pad enregistre ; sinon il rappelle. Une mémoire vide ne rappelle rien.
[bloc] = [n for n in pl.flow(ctx["widget_id"])["nodes"] if n["type"] == "record_into_scene"]
pleine = pl.entity("scene", bloc["data"]["scene_id"])["entries"]
ctx["geste"] = "enregistrer" if pl.state.get("arme", scope="view") else "rappeler" if pleine else ""
if ctx["geste"]:
    await pl.call_local($reperer, "arreter")
"""

RETENIR = """# Cette mémoire est maintenant en place : son pad s'éclaire et prend la couleur de sa lumière.
moi = pl.widget(ctx["widget_id"])
pl.state.set("arme", False, scope="view")
pl.state.set("memoire", moi.local_no, scope="view")
ctx["aveugle"] = bool(pl.state.get("aveugle", scope="view"))

[bloc] = [n for n in pl.flow(ctx["widget_id"])["nodes"] if n["type"] == "record_into_scene"]
canaux = {}
for e in pl.entity("scene", bloc["data"]["scene_id"])["entries"]:
    canaux[e["device_id"], e["channel"]] = e["value"]
melange = [0, 0, 0]
for p in pl.entities("fixture", ctx["project_id"]):
    valeur = {role: canaux.get((p["device_id"], p["base_channel"] + n), 0) for role, n in p["roles"].items()}
    # Un projecteur blanc compte peu : la couleur des autres dit mieux de quelle mémoire il s'agit.
    teinte = [valeur[r] for r in ("red", "green", "blue")] if "red" in valeur else [40, 33, 25]
    melange = [m + t * valeur["dimmer"] for m, t in zip(melange, teinte)]
    if "pan" in valeur:
        await pl.call_local($lyre, "placer", x=valeur["pan"] / 255, y=valeur["tilt"] / 255)
# Sans la part commune aux trois, qui n'est que du blanc, la couleur reste franche.
melange = [m - min(melange) * 3 // 4 for m in melange]
fort = max(melange)
moi.set(color="#%02x%02x%02x" % tuple(m * 255 // fort for m in melange) if fort else "#111111")
await pl.call_local($enregistrer, "voyants")
"""

ARMER = """pl.state.toggle("arme", scope="view")
await pl.call_local($enregistrer, "voyants")
"""
CORRIGER = """# La mémoire en place, celle dont le pad est éclairé.
memoire = pl.state.get("memoire", scope="view")
await pl.call_local(memoire or $corriger, "corriger" if memoire else "refus")
"""
SIGNE = """moi = pl.widget(ctx["widget_id"])
await moi.color("$couleur")
await pl.wait(0.8)
await moi.color(moi.style["color"])
"""
ENTRER = """if not pl.state.get("aveugle", scope="view"):
    pl.state.set("avant", pl.state.get("memoire", scope="view"), scope="view")
pl.state.set("aveugle", True, scope="view")
await pl.call_local($enregistrer, "voyants")
"""
SORTIR = """pl.state.set("aveugle", False, scope="view")
await pl.call_local($enregistrer, "voyants")
"""
ANNULER = """# La mémoire en place redevient celle d'avant l'aveugle.
if pl.state.get("aveugle", scope="view"):
    pl.state.set("memoire", pl.state.get("avant", scope="view"), scope="view")
""" + SORTIR
REPERER = """ctx["repere"] = pl.state.toggle("repere", scope="view")
await pl.call_local($enregistrer, "voyants")
"""
REPERE = """ctx["repere"] = bool(pl.state.get("repere", scope="view"))
"""
ARRETER = """pl.state.set("repere", False, scope="view")
await pl.call_local($enregistrer, "voyants")
"""
ZERO = """# Plus aucune mémoire n'est en place : CORRIGER n'a plus rien à changer.
await pl.call_local($reperer, "arreter")
pl.state.set("memoire", None, scope="view")
await pl.call_local($lyre, "placer", x=0.5, y=0.5)
await pl.call_local($enregistrer, "voyants")
"""
FADERS = """# Les faders se placent sur ce que ce pad vient de régler.
for numero, niveau in $niveaux:
    fader = pl.widget_id(numero)
    pl.state.set("fader_value", niveau, scope="widget", scope_id=fader)
    await pl.widget(fader).value(niveau)
"""
PLACER = """pl.state.set("lyre", (ctx["x"], ctx["y"]), scope="view")
await pl.emit(command="set_value", x=ctx["x"], y=ctx["y"])
"""


def _code(code: str, **valeurs) -> str:
    return Template(code).substitute(
        NUMEROS, gris=GRIS, memoires=[NUMEROS[f"memoire{i}"] for i in range(MEMOIRES)], **valeurs
    )


def _script(code: str, *suite: Bloc, **valeurs) -> Bloc:
    return Bloc("script", {"code": _code(code, **valeurs)}, {"default": list(suite)} if suite else {})


def _si(expression: str, vrai: Bloc, faux: Bloc | None = None) -> Bloc:
    return Bloc("condition", {"expression": expression}, {"true": [vrai], **({"false": [faux]} if faux else {})})


def _rgb(couleur: str) -> dict[str, int]:
    return {role: int(couleur[at : at + 2], 16) for role, at in (("red", 1), ("green", 3), ("blue", 5))}


def _roles(ids: list[int], fade: float, **valeurs: int) -> Bloc:
    roles = [{"role": role, "source": "fixed", "value": v} for role, v in valeurs.items()]
    return Bloc("dmx_roles", {"fixture_ids": ids, "roles": roles, "fade": fade})


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    vue.archive.init_script = _code(OUVERTURE, faders=[NUMEROS[f] for f in ("intensite", "rouge", "vert", "bleu")])

    def poser(nom: str, kind: str, col: int, row: int, w: int, h: int, *blocs: Bloc, **reste) -> None:
        assert vue.widget(kind, col, row, w, h, *blocs, **reste).local_no == NUMEROS[nom]

    for i, (nom, angle) in enumerate(PLATEAU):
        poser(f"faisceau{i}", "beam", i, 0, 1, 3, label=nom, fixture_id=materiel.id(nom), angle=angle)

    # Le choix des projecteurs, un pad sous chaque faisceau.
    def montrer() -> Bloc:
        return Bloc("show_selection", {
            "first_pad": NUMEROS["choix0"], "count": len(PLATEAU) + len(GROUPES), "dim": 30,
        })

    def choisir(noms: list[str], mode: str) -> Bloc:
        data = {"fixture_ids": [materiel.id(nom) for nom in noms], "mode": mode}
        return Bloc("select_fixture", data, {"default": [montrer(), _script('await pl.call_local($reperer, "suivre")\n')]})

    for i, (nom, _) in enumerate(PLATEAU):
        poser(f"choix{i}", "pad", i, 3, 1, 1, choisir([nom], "toggle"), label=nom, color=CHOIX)
    for col, (nom, noms) in enumerate(GROUPES.items()):
        poser(nom, "pad", col, 4, 1, 1, choisir(noms, "replace"), label=nom, color="#4338ca")
    poser("aucun", "pad", 4, 4, 1, 1, choisir([], "replace"), entrees={"montrer": [montrer()]}, label="Aucun", color=GRIS)

    def bouton(nom: str, col: int, row: int, w: int, label: str, color: str, *blocs: Bloc, **entrees) -> None:
        poser(nom, "pad", col, row, w, 1, *blocs, entrees=entrees or None, label=label, color=color)

    bouton("enregistrer", 8, 5, 2, "ENREGISTRER", "#7f1d1d", _script(ARMER), voyants=[_script(VOYANTS)])
    bouton(
        "corriger", 10, 5, 2, "CORRIGER", "#92400e", _script(CORRIGER),
        fait=[_script(SIGNE, couleur="#16a34a")], refus=[_script(SIGNE, couleur="#dc2626")],
    )
    bouton("aveugle", 8, 6, 2, "AVEUGLE", "#3b2a63", Bloc("blind_enter", {}, {"blind": [_script(ENTRER)]}))
    bouton("appliquer", 10, 6, 1, "Appliquer", GRIS, _script(SORTIR, Bloc("blind_apply", {"fade": 2})))
    bouton("annuler", 11, 6, 1, "Annuler", GRIS, _script(ANNULER, Bloc("blind_discard")))

    # Repérer suit le choix : sans projecteur choisi, il attend le suivant.
    eteindre = Bloc("highlight", {"action": "off"})
    allumer = Bloc("highlight", {"action": "on"}, {"error": [eteindre]})
    bouton(
        "reperer", 8, 7, 2, "REPÉRER", GRIS, _script(REPERER, _si("repere", allumer, eteindre)),
        suivre=[_script(REPERE, _si("repere", allumer))],
        arreter=[_script(REPERE, _si("repere", _script(ARRETER, eteindre)))],
    )
    tous = [materiel.id(nom) for nom, _ in PLATEAU]
    niveaux = [(NUMEROS["intensite"], 0), *((NUMEROS[f], 1) for f in ("rouge", "vert", "bleu"))]
    bouton(
        "zero", 10, 7, 2, "TOUT À ZÉRO", "#111111",
        _script(ZERO, _roles(tous, 0, dimmer=0, **_rgb("#ffffff"), pan=128, tilt=128)),
        _script(FADERS, niveaux=niveaux),
    )

    def doux(bloc: Bloc) -> Bloc:
        """Un pad déplace ces faders : celui d'un contrôleur doit d'abord les rejoindre."""
        return Bloc("soft_takeover", {}, {"passed": [bloc]})

    for col, (nom, label, role) in enumerate([
        ("intensite", "Intensité", "dimmer"), ("rouge", "Rouge", "red"), ("vert", "Vert", "green"), ("bleu", "Bleu", "blue"),
    ]):
        regler = Bloc("dmx_roles", {"fixture_ids": [], "roles": [{"role": role, "source": "v"}], "fade": 0})
        poser(nom, "slider", col, 5, 1, 3, doux(regler), label=label)
    orienter = Bloc("dmx_roles", {
        "fixture_ids": [materiel.id("Lyre")],
        "roles": [{"role": "pan", "source": "x"}, {"role": "tilt", "source": "y"}], "fade": 0,
    })
    garder = _script('pl.state.set("lyre", (ctx["x"], ctx["y"]), scope="view")\n')
    poser("lyre", "xy", 4, 5, 3, 3, orienter, garder, entrees={"placer": [_script(PLACER)]}, label="Lyre")

    # Des mémoires à elle : aucune autre vue ne s'en sert, et aucun pad d'ici n'écrit ailleurs.
    for i in range(MEMOIRES):
        reglages = _plateau(DEPART[i]) if i < len(DEPART) else {}
        memoire = materiel.memoire_partielle(f"Pupitre : mémoire {i + 1}", reglages)

        def en_place(fade: float) -> Bloc:
            """Mise en place, et tous ses canaux comptés comme touchés. En aveugle, la lumière ne bouge pas."""
            rappel = {"scene_id": memoire, "fade": 0}
            direct = Bloc("blind_enter", {}, {"blind": [Bloc("recall_scene", rappel, {
                "success": [Bloc("blind_apply", {"fade": fade})], "error": [Bloc("blind_discard")],
            })]})
            return _script(RETENIR, _si("aveugle", Bloc("recall_scene", rappel), direct))

        enregistrer = Bloc("record_into_scene", {"scene_id": memoire}, {"success": [en_place(0)]})
        corriger = Bloc("correct_scene", {"scene_id": memoire}, {
            "success": [en_place(0), _script('await pl.call_local($corriger, "fait")\n')],
            "error": [_script('await pl.call_local($corriger, "refus")\n')],
        })
        poser(
            f"memoire{i}", "pad", i, 8, 1, 1,
            _script(CHOISIR, _si("geste == 'enregistrer'", enregistrer, _si("geste == 'rappeler'", en_place(2)))),
            entrees={"corriger": [corriger]}, label=f"Mém. {i + 1}", color=_couleur(DEPART[i]) if reglages else GRIS,
        )

    for col, (nom, couleur) in enumerate(COULEURS, start=5):
        faders = [(NUMEROS[f], v / 255) for f, v in zip(("rouge", "vert", "bleu"), _rgb(couleur).values())]
        vue.widget(
            "pad", col, 4, 1, 1, _roles([], 0.5, **_rgb(couleur)), _script(FADERS, niveaux=faders),
            label=nom, color=couleur,
        )
    vue.widget("slider", 7, 5, 1, 3, doux(Bloc("grand_master", {"source": "v", "level": 100})), label="Général")
    return vue


def _plateau(niveaux: dict[str, int | tuple[int, str]]) -> dict[str, dict[str, int]]:
    """Tout le plateau, projecteurs éteints compris : la mémoire ne laisse rien de la lumière d'avant."""
    reglages = {}
    for nom, _ in PLATEAU:
        niveau = niveaux.get(nom, 0)
        niveau, couleur = niveau if isinstance(niveau, tuple) else (niveau, "#ffffff")
        reglages[nom] = {"dimmer": niveau}
        if nom not in ("Face jardin", "Face cour", "Douche"):
            reglages[nom] |= _rgb(couleur)
    reglages["Lyre"] |= {"pan": 128, "tilt": 128}
    return reglages


def _couleur(niveaux: dict[str, int | tuple[int, str]]) -> str:
    """La couleur d'une mémoire livrée : celle de ses projecteurs LED, comme le fera son pad ensuite."""
    par = niveaux["Par 1"]
    assert isinstance(par, tuple)
    return par[1]
