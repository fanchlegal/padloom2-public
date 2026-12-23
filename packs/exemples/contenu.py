"""Le projet « Exemples » entier : le matériel partagé, l'accueil, puis chaque vue."""

from . import materiel, plateau
from .projet import Bloc, Projet, flow
from .vues import VUES, coulisses, pads

_COLONNES, _LIGNES = 4, 3
_COULEURS = [
    "#7c3aed", "#0f766e", "#db2777", "#ca8a04", "#a21caf", "#0891b2", "#ea580c", "#16a34a", "#2563eb", "#dc2626",
    "#4338ca",
]

OUVRIR = """# La régie précédente s'arrête d'abord : son, séquence et lumière ne se mêlent pas à la suivante.
await pl.call_local(1, "place nette")
"""
# *Changer de vue* s'adresse à tous les écrans : la régie en plein spectacle passerait aux coulisses.
OUVRIR_COULISSES = """# Un second poste : rien ne s'arrête, et seuls les écrans qui montrent l'accueil changent de vue.
import live

coulisses = next(v.id for v in pl.views() if v.name == "Coulisses")  # dans ce projet seulement
for ecran, vue in list(live._connection_views.items()):
    if vue == ctx["view_id"]:
        try:
            await ecran.send_json({"type": "view_changed", "view_id": coulisses})
        except Exception:
            pass  # un écran qui vient de se fermer
"""


def _reglages(projet: Projet, kind: str, champ: str) -> list:
    """Les valeurs d'un réglage dans tous les blocs de cette sorte (`""` : toutes les sortes), sans doublon."""
    blocs = [(n["type"], n["data"]) for v in projet.archive.views for w in v.widgets if w.flow for n in w.flow["nodes"]]
    blocs += [(b["type"], b["config"]) for e in projet.archive.entities for b in e.data.get("blocks", [])]
    return list(dict.fromkeys(data[champ] for sorte, data in blocs if champ in data and kind in ("", sorte)))


def _place_nette(projet: Projet) -> list[Bloc]:
    """Tout ce que ces vues savent lancer, arrêté. Pas un *Panic* : il noircirait aussi les vrais projecteurs
    d'un autre projet."""
    noir = next(
        w.id for v in projet.archive.views if v.name == pads.TITRE for w in v.widgets if w.style["label"] == "NOIR"
    )
    # Les séquences et les submasters d'abord : ils rallumeraient ce que NOIR éteint.
    # Le général remonte en dernier, une fois le noir fait : Projection et DJ n'ont pas de fader pour le remonter.
    general = Bloc("grand_master", {"source": "fixed", "level": 100})
    suite = Bloc("trigger_widget", {"widget_id": noir}, {"default": [general]})
    for memoire in _reglages(projet, "submaster", "scene_id"):
        suite = Bloc("submaster", {"scene_id": memoire, "source": "fixed", "level": 0}, {"success": [suite]})
    for sequence in [e.id for e in projet.archive.entities if e.kind == "sequence"]:
        suite = Bloc("stop_sequence", {"sequence_id": sequence}, {"default": [suite]})
    # Le pupitre laissé en aveugle ou en train de repérer : NOIR ne sortirait pas. Il repartira de zéro.
    suite = Bloc("highlight", {"action": "off"}, {"success": [suite]})
    return [
        Bloc("blind_discard", {}, {"live": [suite]}),
        Bloc("script", {"code": 'pl.state.set("pupitre-ouvert", False)\npl.state.set("soiree-ouverte", False)\n'}),
        *(Bloc("audio_stop", {"channel": groupe, "fade": 0.5}) for groupe in _reglages(projet, "", "channel")),
        *(Bloc("reset_step", {"name": liste}) for liste in _reglages(projet, "next_step", "name")),
    ]


def build() -> Projet:
    projet = Projet("Exemples")
    commun = materiel.build(projet)
    plateau.build(projet, commun)
    accueil = projet.vue("Accueil", "Ouvrir une régie.", cols=_COLONNES, rows=_LIGNES, cell=232)
    # Grille pleine : le premier pad des premières lignes est deux fois plus large, autant qu'il manque de vues.
    larges = _COLONNES * _LIGNES - len(VUES)
    cases = [
        (colonne, ligne, 2 if colonne == 0 and ligne < larges else 1)
        for ligne in range(_LIGNES) for colonne in range(_COLONNES) if colonne != 1 or ligne >= larges
    ]
    ouvrir = []
    for module, couleur, (colonne, ligne, largeur) in zip(VUES, _COULEURS, cases, strict=True):
        vue = module.build(projet, commun)
        if module is coulisses:
            ouvrir.append(Bloc("script", {"code": OUVRIR_COULISSES}))
        else:
            changer = Bloc("switch_view", {"target_view_id": vue.id})
            ouvrir.append(Bloc("script", {"code": OUVRIR}, {"default": [changer]}))
        accueil.widget("pad", colonne, ligne, largeur, 1, ouvrir[-1], label=module.TITRE, color=couleur)
    accueil.archive.widgets[0].flow = flow(ouvrir[0], entrees={"place nette": _place_nette(projet)})
    return projet
