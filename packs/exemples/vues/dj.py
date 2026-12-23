"""Deux platines face à face, chacune avec sa liste de sons, et la table de mixage au milieu.

Ce qu'une platine retient, dans l'état de la vue : le son `choisi` dans sa liste, celui que LECTURE a lancé (`joué`),
sa `boucle` (« début » marqué, puis « tourne »), les `appuis` sur Tempo et si `effacer` attend un repère. Les repères et le
tempo, eux, sont enregistrés dans la liste, par morceau : ils survivent à un redémarrage et partent avec le projet.
"""

from .. import sons
from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "DJ"
RESUME = "Choisir ses morceaux et les mixer : croisement, tempo, égaliseur, effets, repères, boucles."

GRIS, LECTURE, STOP, BOUCLE, ATTENTE = "#2a2a3a", "#16a34a", "#dc2626", "#7c3aed", "#d97706"
VOLUME = 0.7
FONDU = 8  # d'une platine à l'autre, en secondes
COURSE = 16  # du fader de vitesse, en % de chaque côté : de quoi caler 110 sur 126

# À l'ouverture : les réglages à plat, les faders et le croisement là où on les avait laissés, les listes sur
# le morceau choisi, prêt à partir.
SCRIPT = """for numero in {a_plat}:
    await pl.run_widget(pl.widget_id(numero), None, {{}})
for nom in ("Platine A", "Platine B"):
    await pl.widget(nom).value(pl.state.get(nom, {volume}, scope="view"))
await pl.widget("Croisement").value(pl.state.get("Croisement", 0.5, scope="view"))
for nom, numero, depart in {listes}:
    fichier = pl.state.get("choisi " + nom, depart, scope="view")
    await pl.widget(pl.widget_id(numero)).emit("choisi", file=fichier)
    await pl.call_local(numero, "voyants")
    await pl.audio.preload(fichier)
"""

CROISEMENT = f"""# À gauche la platine A seule, à droite la B, au milieu les deux ensemble.
v = ctx.get("v")
if v is None:
    v = pl.state.get("Croisement", 0.5, scope="view")
else:
    pl.state.set("Croisement", v, scope="view")
    if ctx.get("trigger_source") != "block":
        pl.state.set("fondu", None, scope="view")  # un doigt sur le bouton arrête le fondu en cours
for nom, part in (("Platine A", 2 - 2 * v), ("Platine B", 2 * v)):
    pl.audio.set_volume(nom, min(1, part) * pl.state.get(nom, {VOLUME}, scope="view"))
"""

VERS = f"""# Tourne le bouton Croisement jusqu'au bout en {FONDU:g} secondes.
import time

depart = pl.state.get("Croisement", 0.5, scope="view")
debut = time.monotonic()
pl.state.set("fondu", debut, scope="view")
avance = 0
while avance < 1:
    await pl.wait(0.05)
    if pl.state.get("fondu", scope="view") != debut:
        break
    avance = min(1, (time.monotonic() - debut) / {FONDU:g})
    v = depart + ({{cible}} - depart) * avance
    await pl.widget("Croisement").value(v)
    await pl.widget("Croisement").trigger(v=v)
"""

FADER = """if "v" in ctx:
    pl.state.set("{platine}", ctx["v"], scope="view")
"""

FILTRE = """# Au milieu, rien. À gauche les aigus s'en vont, à droite le grave.
v = ctx.get("v", 0.5)
pl.audio.set_lowpass("{platine}", min(1, 2 * v))
pl.audio.set_highpass("{platine}", min(1, 2 - 2 * v))
"""

PRET = """# Le morceau part muet : on attend qu'il joue pour le régler.
for _ in range(300):
    if pl.audio.position("{platine}") is not None:
        break
    await pl.wait(0.01)
"""

CHOISIR = """# Le morceau touché attend LECTURE : rien n'est coupé.
fichier = ctx.get("file")
if fichier:
    pl.state.set("choisi {platine}", fichier, scope="view")
    await pl.widget(ctx["widget_id"]).emit("choisi", file=fichier)  # les autres écrans
    await pl.audio.preload(fichier)
"""

VOYANTS = """# Un repère posé s'allume, la boucle et Effacer montrent où ils en sont.
fichier = pl.state.get("joué {platine}", scope="view")
if fichier is None or pl.audio.status("{platine}") == "stopped":
    fichier = pl.state.get("choisi {platine}", "{depart}", scope="view")
poses = pl.widget(pl.widget_id({liste})).style.get("reperes", dict()).get(fichier, dict())
for nom in ("1", "2", "3"):
    await pl.widget(pl.widget_id({reperes} + int(nom) - 1)).color("{couleur}" if nom in poses else "{gris}")
await pl.widget(pl.widget_id({tempo})).color("{couleur}" if "tempo" in poses else "{gris}")
boucle = pl.state.get("boucle {platine}", scope="view")
await pl.widget(pl.widget_id({boucle})).color(dict(début="{attente}", tourne="{violet}").get(boucle, "{gris}"))
await pl.widget(pl.widget_id({effacer})).color("{rouge}" if pl.state.get("effacer {platine}", scope="view") else "{gris}")
await pl.call_local({liste}, "vitesse")
"""

VITESSE = """# Le fader montre la vraie vitesse, et au-dessus le tempo qu'on entend.
fichier = pl.state.get("joué {platine}", scope="view")
vitesse = pl.audio.speed("{platine}")
if fichier is None or vitesse is None:
    fichier = pl.state.get("choisi {platine}", "{depart}", scope="view")
tempo = pl.widget(pl.widget_id({liste})).style.get("reperes", dict()).get(fichier, dict()).get("tempo")
fader = pl.widget(pl.widget_id({vitesse}))
await fader.value(0.5 + ((vitesse or 1) - 1) * 100 / {course} / 2)
await fader.emit("set_label", label=f"{{tempo * (vitesse or 1):.1f}}".replace(".", ",") if tempo else "Vitesse")
"""

TEMPO = """# Taper en mesure, quatre fois au moins : l'écart entre les appuis donne le tempo, le dernier donne le temps.
from statistics import linear_regression, mean, median

fichier = pl.state.get("joué {platine}", scope="view")
if pl.audio.status("{platine}") == "stopped":
    fichier = pl.state.get("choisi {platine}", "{depart}", scope="view")
liste = pl.widget(pl.widget_id({liste}))
tous = dict(liste.style.get("reperes", dict()))
poses = dict(tous.get(fichier, dict()))
appuis = pl.state.get("appuis {platine}", scope="view") or []
if pl.state.get("effacer {platine}", scope="view"):
    pl.state.set("effacer {platine}", False, scope="view")
    appuis = []
    poses.pop("tempo", None)
    poses.pop("temps", None)
elif pl.audio.status("{platine}") == "playing":
    ici = pl.audio.heard("{platine}")
    if appuis and not 0 < ici - appuis[-1] < 2:
        appuis = []  # deux secondes sans taper, ou un saut dans le morceau : on recommence
    appuis = [*appuis, ici][-64:]
    if len(appuis) >= 4:
        ecarts = [b - a for a, b in zip(appuis, appuis[1:])]
        rangs = [0]
        for ecart in ecarts:
            rangs.append(rangs[-1] + max(1, round(ecart / median(ecarts))))  # un temps sauté compte quand même
        duree, debut = linear_regression(rangs, appuis)
        tempo = 60 / duree
        # Le doigt tremble, d'un centième de seconde au moins : tant que le nombre entier le plus proche reste
        # plausible, c'est lui. Plus on tape, moins on arrondit.
        reste = sum((a - debut - duree * r) ** 2 for a, r in zip(appuis, rangs)) / (len(appuis) - 2)
        doute = tempo / duree * (max(reste, 0.01**2) / sum((r - mean(rangs)) ** 2 for r in rangs)) ** 0.5
        if abs(tempo - round(tempo)) < 3 * doute:
            tempo = round(tempo)
        poses["tempo"] = round(tempo, 3)
        poses["temps"] = round(mean(appuis) + (rangs[-1] - mean(rangs)) * 60 / tempo, 4)
pl.state.set("appuis {platine}", appuis, scope="view")
if poses != tous.get(fichier, dict()):
    tous[fichier] = poses
    liste.set(reperes=tous)
"""

CALER = """# Au tempo de l'autre platine, puis sur son temps : le morceau se déplace d'un demi-temps au plus.
from math import log


def grille(nom, liste):
    fichier = pl.state.get("joué " + nom, scope="view")
    poses = pl.widget(pl.widget_id(liste)).style.get("reperes", dict()).get(fichier, dict())
    return poses if pl.audio.status(nom) == "playing" and "tempo" in poses else None


moi, autre = grille("{platine}", {liste}), grille("{autre}", {autre_liste})
cale = False
if moi and autre:
    # Un morceau deux fois plus lent ou plus rapide se cale un temps sur deux.
    son_tempo = autre["tempo"] * pl.audio.speed("{autre}")
    vitesse = min((son_tempo / moi["tempo"] * m for m in (0.5, 1, 2)), key=lambda v: abs(log(v)))
    cale = abs(vitesse - 1) <= {course} / 100
if cale:
    pl.audio.set_speed("{platine}", vitesse)
    temps = 60 / max(son_tempo, moi["tempo"] * vitesse)
    retard = (pl.audio.heard("{autre}") - autre["temps"]) / pl.audio.speed("{autre}")
    retard -= (pl.audio.heard("{platine}") - moi["temps"]) / vitesse
    saut = (retard + temps / 2) % temps - temps / 2
    if saut > 0 and pl.state.get("boucle {platine}", scope="view") == "tourne":
        saut -= temps  # en avant, il sortirait de la boucle
    ici = pl.audio.position("{platine}")
    if ici + saut * vitesse < 0:
        saut += temps
    pl.audio.seek("{platine}", ici + saut * vitesse)
    await pl.call_local({liste}, "vitesse")
await pl.widget(ctx["widget_id"]).color("{vert}" if cale else "{rouge}")
await pl.wait(1)
await pl.widget(ctx["widget_id"]).color("{gris}")
"""

LANCER = """# Le même morceau : pause ou reprise. Un autre choisi dans la liste : il remplace celui qui joue.
choisi = pl.state.get("choisi {platine}", "{depart}", scope="view")
statut = pl.audio.status("{platine}")
ctx["lancer"] = statut == "stopped" or choisi != pl.state.get("joué {platine}", scope="view")
if ctx["lancer"]:
    pl.audio.stop("{platine}")
    ctx["file"] = choisi
    pl.state.set("joué {platine}", choisi, scope="view")
    pl.state.set("boucle {platine}", None, scope="view")
    pl.state.set("appuis {platine}", None, scope="view")
elif statut == "playing":
    pl.audio.pause("{platine}")
else:
    pl.audio.resume("{platine}")
"""

REPERE = """# Vide : retient cet endroit du morceau. Posé : y va.
fichier = pl.state.get("joué {platine}", scope="view")
ici = pl.audio.position("{platine}")
if pl.audio.status("{platine}") == "stopped":
    fichier = pl.state.get("choisi {platine}", "{depart}", scope="view")
liste = pl.widget(pl.widget_id({liste}))
tous = dict(liste.style.get("reperes", dict()))
poses = dict(tous.get(fichier, dict()))
if pl.state.get("effacer {platine}", scope="view"):
    pl.state.set("effacer {platine}", False, scope="view")
    poses.pop("{nom}", None)
elif ici is None:
    poses = None  # rien ne joue : ni endroit à retenir, ni saut
elif "{nom}" in poses:
    pl.audio.loop_clear("{platine}")
    pl.state.set("boucle {platine}", None, scope="view")
    pl.audio.seek("{platine}", poses["{nom}"])
    poses = None
else:
    poses["{nom}"] = round(ici, 3)
if poses is not None:
    tous[fichier] = poses
    liste.set(reperes=tous)
"""

ARRETE = """pl.state.set("boucle {platine}", None, scope="view")
await pl.call_local({liste}, "voyants")
"""

EFFACER = """pl.state.toggle("effacer {platine}", scope="view")
"""

DEBUT = """pl.audio.loop_clear("{platine}")
pl.state.set("boucle {platine}", None, scope="view")
pl.audio.seek("{platine}", 0)
"""

DECALER = """# Vingt millisecondes à la fois, pour remettre les deux morceaux ensemble à l'oreille.
ici = pl.audio.position("{platine}")
if ici is not None:
    pl.audio.seek("{platine}", ici + {secondes})
"""

BOUCLER = """# Premier appui : le début. Deuxième : la fin, et ça tourne. Troisième : le morceau continue.
etat = pl.state.get("boucle {platine}", scope="view")
if pl.audio.position("{platine}") is None:
    etat = None
elif etat is None:
    pl.audio.loop_mark_start("{platine}")
    etat = "début"
elif etat == "début":
    etat = "tourne" if pl.audio.loop_mark_end("{platine}") else "début"
else:
    pl.audio.loop_clear("{platine}")
    etat = None
pl.state.set("boucle {platine}", etat, scope="view")
"""


def _script(code: str, **suite: list[Bloc]) -> Bloc:
    return Bloc("script", {"code": code}, suite)


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)

    croisement = vue.widget("knob", 5, 3, 2, 2, _script(CROISEMENT), label="Croisement")
    croiser = Bloc("trigger_widget", {"widget_id": croisement.id, "v": None})

    def platine(nom: str, depart: str, couleur: str, gauche: int, fader: int) -> tuple[int, int]:
        """Une platine de cinq colonnes, dont une pour le tempo et les faders, du côté de la table de mixage.
        Renvoie les numéros d'« À plat » et de la liste."""
        groupe = {"channel": nom}
        reglages = gauche if fader > gauche else gauche + 1

        def code(script: str, **valeurs) -> str:
            return script.format(platine=nom, depart=depart, liste=liste, course=COURSE, **valeurs)

        # Les voyants désignent des widgets posés juste après la liste, dans cet ordre.
        liste = vue.prochain_no
        repere, boucle, effacer, tempo, vitesse = liste + 1, liste + 4, liste + 5, liste + 6, liste + 7
        rafraichir = _script(f'await pl.call_local({liste}, "voyants")')
        voyants = code(
            VOYANTS, reperes=repere, boucle=boucle, effacer=effacer, couleur=couleur, gris=GRIS, attente=ATTENTE,
            violet=BOUCLE, rouge=STOP, tempo=tempo,
        )
        vue.widget(
            "soundlist", reglages, 1, 4, 2, _script(code(CHOISIR), default=[rafraichir]),
            entrees={"voyants": [_script(voyants)], "vitesse": [_script(code(VITESSE, vitesse=vitesse))]},
            label=f"Morceaux {nom[-1]}", folder="exemples/musiques", color=couleur,
            reperes={fichier: {"tempo": sons.TEMPO, "temps": 0} for fichier in (minuit, soleil)},
        )
        for i in range(3):
            aller = _script(code(REPERE, nom=str(i + 1)), default=[rafraichir])
            vue.widget("pad", gauche + 2 + i, 8, 1, 1, aller, label=f"Repère {i + 1}", color=GRIS)
        vue.widget(
            "pad", reglages + 3, 6, 1, 1, _script(code(BOUCLER), default=[rafraichir]), label="Boucle", color=GRIS
        )
        vue.widget(
            "pad", reglages + 3, 7, 1, 1, _script(code(EFFACER), default=[rafraichir]), label="Effacer", color=GRIS
        )
        vue.widget("pad", fader, 1, 1, 1, _script(code(TEMPO), default=[rafraichir]), label="Tempo", color=GRIS)
        vue.widget(
            "slider", fader, 2, 1, 3,
            Bloc("audio_speed", {**groupe, "range": COURSE}, {
                "default": [_script(f'await pl.call_local({liste}, "vitesse")')],
            }),
            label="Vitesse",
        )
        vue.widget("pad", reglages, 7, 1, 1, _script(code(DEBUT), default=[rafraichir]), label="Début", color=GRIS)
        for i, (titre, secondes) in enumerate((("Retard", -0.02), ("Avance", 0.02)), 1):
            decaler = _script(code(DECALER, secondes=secondes))
            vue.widget("pad", reglages + i, 7, 1, 1, decaler, label=titre, color=GRIS)

        vue.widget("spectrum", gauche, 0, 5, 1, label=f"Spectre {nom[-1]}", columns=30, color=couleur, **groupe)

        def tourner(i: int, titre: str, neutre: float, bloc: Bloc) -> Bloc:
            bouton = vue.widget("knob", reglages + i % 4, 5 + i // 4, 1, 1, bloc, label=titre)
            return Bloc("trigger_widget", {"widget_id": bouton.id, "v": neutre})

        echo = {**groupe, "time_ms": 375, "feedback": 45}
        neutres = [
            tourner(0, "Grave", 0.5, Bloc("audio_eq_low", groupe)),
            tourner(1, "Médium", 0.5, Bloc("audio_eq_mid", groupe)),
            tourner(2, "Aigu", 0.5, Bloc("audio_eq_high", groupe)),
            tourner(3, "Filtre", 0.5, _script(FILTRE.format(platine=nom))),
            tourner(4, "Écho", 0, Bloc("audio_delay", echo)),
            tourner(5, "Réverb", 0, Bloc("audio_reverb", {**groupe, "size": 75, "damping": 30})),
        ]
        vue.widget("slider", fader, 5, 1, 3, _script(FADER.format(platine=nom), default=[croiser]), label=nom)
        a_plat = vue.widget("pad", reglages + 2, 6, 1, 1, *neutres, label="À plat", color=GRIS)

        # Muet au départ, puis au volume du croisement et sans effet.
        entree = _script(PRET.format(platine=nom), default=[
            Bloc("trigger_widget", croiser.data, {
                "default": [Bloc("audio_seek", {**groupe, "seconds": 0}, {
                    "default": [Bloc("trigger_widget", {"widget_id": a_plat.id, "v": None}), rafraichir],
                })],
            }),
        ])
        jouer = Bloc(
            "audio_play_chosen", {**groupe, "file": depart, "volume": 0}, {"on_start": [entree], "on_end": [rafraichir]}
        )
        lecture = vue.widget(
            "pad", gauche, 8, 2, 1,
            _script(code(LANCER), default=[Bloc("condition", {"expression": "lancer"}, {"true": [jouer]})]),
            label="LECTURE", color=LECTURE,
        )
        vue.widget("audioplayer", reglages, 3, 4, 2, label=f"Lecteur {nom[-1]}", source_widget_id=lecture.id)
        return a_plat.local_no, liste

    minuit = projet.sound("exemples/musiques/minuit.flac", sons.morceau_1())
    soleil = projet.sound("exemples/musiques/plein-soleil.flac", sons.morceau_2())
    plat_a, liste_a = platine("Platine A", minuit, "#0891b2", 0, 4)
    plat_b, liste_b = platine("Platine B", soleil, "#db2777", 7, 7)
    vue.archive.init_script = SCRIPT.format(
        a_plat=[plat_a, plat_b], volume=VOLUME,
        listes=[("Platine A", liste_a, minuit), ("Platine B", liste_b, soleil)],
    )

    listes = {"Platine A": liste_a, "Platine B": liste_b}
    for col, nom, autre in ((5, "Platine A", "Platine B"), (6, "Platine B", "Platine A")):
        couleur = "#0891b2" if col == 5 else "#db2777"
        vue.widget("meter", col, 0, 1, 3, label=nom[-1], channel=nom, orientation="vertical", color=couleur)
        vue.widget("pad", col, 5, 1, 1, _script(VERS.format(cible=col - 5)), label=f"Vers {nom[-1]}", color=couleur)
        caler = CALER.format(
            platine=nom, autre=autre, liste=listes[nom], autre_liste=listes[autre], course=COURSE,
            vert=LECTURE, rouge=STOP, gris=GRIS,
        )
        vue.widget("pad", col, 6, 1, 1, _script(caler), label=f"Caler {nom[-1]}", color=GRIS)
    vue.widget(
        "pad", 5, 7, 2, 2,
        *(
            Bloc("audio_stop", {"channel": nom, "fade": 0.5}, {
                "default": [_script(ARRETE.format(platine=nom, liste=liste))],
            })
            for nom, liste in listes.items()
        ),
        label="STOP", color=STOP,
    )
    return vue
