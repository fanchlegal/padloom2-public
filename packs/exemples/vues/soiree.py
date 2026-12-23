"""La salle des fêtes menée par quelqu'un qui n'est pas technicien : la lumière au-dessus, la musique dessous.

Rien n'y part d'un coup : la lumière fond, une musique remplace l'autre en fondu, et le volume glisse jusqu'au doigt.
*Tout éteindre* se garde appuyé.

Ce que la vue retient, dans son état : l'`ambiance` en place, le `volume` du fader, l'`annonce`, la dernière musique
demandée (`demande`) et celle qui joue (`en_cours`). Deux règles pour que *Tout éteindre* gagne toujours : une musique
encore en préparation regarde si elle est toujours la dernière `demande`, et rien ne touche au volume après la `fin`.
"""

import math

from ..materiel import Materiel
from ..projet import Bloc, Projet, Vue

TITRE = "Soirée"
RESUME = "Une salle des fêtes : quatre lumières, la musique, une annonce."

GRIS, NOIR, ANNONCE = "#2a2a3a", "#111111", "#d97706"
GROUPE = "Soirée"
VOLUME = 0.7
_AMBRE, _OR, _BLANC, _ROSE = (255, 120, 10), (255, 90, 0), (255, 200, 130), (255, 40, 90)
_BLEU, _CIEL, _CYAN, _FUCHSIA, _VIOLET = (30, 70, 255), (90, 140, 255), (0, 190, 255), (255, 0, 160), (120, 0, 255)
# Le pad, les faces, la douche, les contres, puis (intensité, couleur) des projecteurs, des bords vers le centre.
AMBIANCES = [
    ("Arrivée", "#ea580c", 150, 0, (190, *_AMBRE), ((230, _AMBRE), (210, _ROSE), (220, _BLANC))),
    ("Repas", "#ca8a04", 100, 0, (110, *_OR), ((150, _OR), (120, _AMBRE), (140, _AMBRE))),
    ("Discours", "#2563eb", 235, 220, (130, *_BLEU), ((200, _BLEU), (160, _CIEL), (235, _BLANC))),
    ("Danse", "#db2777", 0, 0, (200, *_VIOLET), ((0, _CYAN), (0, _FUCHSIA), (0, _VIOLET))),
]
# La danse ondule doucement, sans jamais clignoter.
VAGUE = {"shape": "sine", "lo": 70, "hi": 255, "period": 6, "spread": 100}

# Rouverte ou rechargée, la vue retrouve ses voyants ; ouverte depuis l'accueil, elle repart de zéro.
OUVERTURE = """if not pl.state.get("soiree-ouverte"):
    pl.state.clear(scope="view")
    pl.state.set("soiree-ouverte", True)
await pl.wait(0.4)  # ouverte sur deux écrans à la fois : le temps que le second se relie
await pl.widget(pl.widget_id({fader})).value(pl.state.get("volume", {volume}, scope="view"))
en_cours = pl.state.get("en_cours", scope="view")
await pl.widget(pl.widget_id({liste})).emit("choisi", file=en_cours[0] if en_cours else "")
await pl.call_local({annonce}, "voyants")
"""

VOYANTS = """# L'ambiance en place reste éclairée, les autres passent en veilleuse.
ambiance = pl.state.get("ambiance", scope="view")
for numero, vif, veilleuse in {ambiances}:
    await pl.widget(pl.widget_id(numero)).color(vif if numero == ambiance else veilleuse)
await pl.widget(ctx["widget_id"]).color("{allume}" if pl.state.get("annonce", scope="view") else "{gris}")
"""

ECLAIRER = """pl.state.set("ambiance", {numero}, scope="view")
"""

ENCORE = """# Le temps du fondu, on a pu toucher autre chose : la vague ne reprendrait plus la main à personne.
ctx["encore"] = pl.state.get("ambiance", scope="view") == {numero}
"""

NIVEAU = """# Le volume glisse jusqu'au fader, plus bas pendant une annonce. Après la fin, il laisse la musique s'en aller.
if "v" in ctx:
    pl.state.set("volume", ctx["v"], scope="view")
if not pl.state.get("fin", scope="view"):
    part = 0.2 if pl.state.get("annonce", scope="view") else 1
    niveau = pl.state.get("volume", {volume}, scope="view") * part
    await pl.audio.fade_volume("{groupe}", niveau, ctx.get("secondes", 0.6))
"""

ANNONCER = """annonce = pl.state.toggle("annonce", scope="view")
await pl.call_local({annonce}, "voyants")
await pl.call_local({volume}, "niveau", secondes=1 if annonce else 2)
"""

JOUER = """# La musique touchée remplace l'autre en fondu ; celle qui joue déjà ne repart pas du début.
fichier = ctx.get("file")
liste = pl.widget(ctx["widget_id"])
if fichier:
    demande = object()
    pl.state.set("demande", demande, scope="view")
    en_cours = pl.state.get("en_cours", scope="view")
    avant = en_cours[0] if en_cours else ""
    await liste.emit("choisi", file=fichier)  # les autres écrans
    if fichier != avant or pl.state.get("fin", scope="view"):
        try:
            await pl.audio.preload(fichier)
        except Exception:
            await liste.emit("choisi", file=avant)  # fichier illisible : l'autre continue
            raise
        # Entre-temps, on a pu toucher une autre musique, ou tout éteindre.
        if pl.state.get("demande", scope="view") is demande:
            moi = (fichier, demande)
            pl.state.set("en_cours", moi, scope="view")
            pl.state.set("fin", False, scope="view")
            part = 0.2 if pl.state.get("annonce", scope="view") else 1
            niveau = pl.state.get("volume", {volume}, scope="view") * part
            try:
                await pl.audio.crossfade(fichier, 2, channel="{groupe}", widget_id=ctx["widget_id"], volume=niveau)
            finally:
                if pl.state.get("en_cours", scope="view") is moi:
                    pl.state.set("en_cours", None, scope="view")
                    await liste.emit("choisi", file="")
"""

FINIR = """pl.state.set("demande", None, scope="view")
pl.state.set("fin", True, scope="view")
pl.state.set("annonce", False, scope="view")
pl.state.set("ambiance", None, scope="view")
"""


def _script(code: str, *suite: Bloc) -> Bloc:
    return Bloc("script", {"code": code}, {"default": list(suite)} if suite else {})


def _veilleuse(couleur: str) -> str:
    return "#" + "".join(f"{int(couleur[at : at + 2], 16) * 45 // 100:02x}" for at in (1, 3, 5))


def _vague(rang: int) -> int:
    """Où la vague commence pour ce projecteur : la mémoire l'y amène, l'effet prend la suite sans à-coup."""
    return round(VAGUE["lo"] + (VAGUE["hi"] - VAGUE["lo"]) * (0.5 - 0.5 * math.cos(2 * math.pi * rang / 6)))


def build(projet: Projet, materiel: Materiel) -> Vue:
    vue = projet.vue(TITRE, RESUME, cols=12, rows=9, cell=72)
    pars = [materiel.par(n) for n in range(1, 7)]
    for i, (par, angle) in enumerate(zip(pars, (35, 15, 0, 0, -15, -35))):
        vue.widget("beam", 2 * i, 0, 2, 3, label=f"Par {i + 1}", fixture_id=par, angle=angle)

    # Les scripts désignent les widgets par leur numéro, dans l'ordre où ils sont posés.
    volume = vue.prochain_no
    annonce, premiere = volume + 1, volume + 2
    liste = premiere + len(AMBIANCES)
    niveau = _script(NIVEAU.format(groupe=GROUPE, volume=VOLUME))
    vue.widget("slider", 5, 5, 2, 4, niveau, entrees={"niveau": [niveau]}, label="Volume")
    rafraichir = _script(f'await pl.call_local({annonce}, "voyants")\n')
    voyants = _script(VOYANTS.format(
        ambiances=[(premiere + i, vif, _veilleuse(vif)) for i, (_, vif, *_) in enumerate(AMBIANCES)],
        allume=ANNONCE, gris=GRIS,
    ))
    vue.widget(
        "pad", 8, 5, 4, 2, _script(ANNONCER.format(annonce=annonce, volume=volume)),
        entrees={"voyants": [voyants]}, label="Annonce", color=GRIS,
    )

    for i, (nom, couleur, face, douche, contre, projecteurs) in enumerate(AMBIANCES):
        danse = nom == "Danse"
        niveaux = {
            f"par_{n}": (_vague(n - 1) if danse else projecteurs[r][0], *projecteurs[r][1])
            for n, r in zip(range(1, 7), (0, 1, 2, 2, 1, 0))
        }
        memoire = materiel.memoire(
            f"Soirée : {nom}", face_jardin=face, face_cour=face, douche=douche,
            contre_jardin=contre, contre_cour=contre, **niveaux,
        )
        # Pas d'arrêt d'effet ailleurs : toute mémoire reprend la vague là où elle en est, sans saut.
        vague = Bloc("effect_fixtures", {
            "name": "soirée", "fixture_ids": pars, "role": "dimmer", "duration": 0, "at_end": "keep", **VAGUE,
        })
        encore = _script(ENCORE.format(numero=premiere + i), Bloc("condition", {"expression": "encore"}, {"true": [vague]}))
        rappel = Bloc("recall_scene", {"scene_id": memoire, "fade": 3}, {"success": [encore]} if danse else {})
        allumer = _script(ECLAIRER.format(numero=premiere + i), rappel, rafraichir)
        vue.widget("pad", 3 * i, 3, 3, 2, allumer, label=nom, color=couleur)

    vue.widget(
        "soundlist", 0, 5, 5, 4, _script(JOUER.format(groupe=GROUPE, volume=VOLUME)),
        label="Musiques", folder="exemples/musiques", color="#7c3aed",
    )
    vue.widget("meter", 7, 5, 1, 4, label="Son", channel=GROUPE, orientation="vertical")
    noir = materiel.memoire("Soirée : noir")
    vue.widget(
        "pad_hold", 8, 7, 4, 2,
        _script(
            FINIR,
            Bloc("audio_stop", {"channel": GROUPE, "fade": 3}),
            Bloc("recall_scene", {"scene_id": noir, "fade": 3}),
            rafraichir,
        ),
        label="Tout éteindre", color=NOIR, seconds=1,
    )
    vue.archive.init_script = OUVERTURE.format(volume=VOLUME, fader=volume, liste=liste, annonce=annonce)
    return vue
