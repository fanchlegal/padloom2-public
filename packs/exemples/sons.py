"""Les sons des exemples, calculés : rien à livrer, aucun droit à demander."""

import io

import numpy as np

RATE = 44100


def _flac(samples: np.ndarray, titre: str | None = None) -> bytes:
    """`titre` : ce qu'affiche le lecteur, à la place du nom de fichier."""
    import soundfile as sf

    out = io.BytesIO()
    with sf.SoundFile(out, "w", RATE, 1, "PCM_16", format="FLAC") as f:
        if titre:
            f.title = titre
        f.write(np.clip(samples, -1, 1))
    return out.getvalue()


def trois_coups() -> bytes:
    """Les trois coups frappés au plancher avant le lever de rideau."""
    t = _t(0.5)
    noise = np.random.default_rng(1).normal(size=t.size)
    knock = 0.7 * np.sin(2 * np.pi * 95 * t) * np.exp(-t * 16) + 0.2 * noise * np.exp(-t * 90)
    out = np.zeros(int(RATE * 3.5))
    for start in (0.0, 1.1, 2.2):
        _pose(out, start, knock)
    return _flac(out, "Les trois coups")


# --- De quoi composer : des notes (numéros MIDI, 69 = la 440) posées sur une bande ---


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(RATE * seconds)) / RATE


def _note(numero: int, seconds: float, chute: float = 3, harmoniques: tuple[float, ...] = (1, 0.4, 0.2, 0.1)) -> np.ndarray:
    """Une corde pincée ; `chute` : plus c'est grand, plus elle s'éteint vite."""
    t = _t(seconds)
    base = 2 * np.pi * 440 * 2 ** ((numero - 69) / 12) * t
    son = sum(force * np.sin(base * rang) for rang, force in enumerate(harmoniques, start=1))
    # Attaque et fin adoucies sur 5 ms : une note coupée net claque.
    return son * np.exp(-t * chute) * np.minimum(1, np.minimum(t, seconds - t) / 0.005)


_CUIVRE = tuple(1 / n for n in range(1, 11))


def _tenue(accord: tuple[int, ...], seconds: float, attaque: float = 0.5, harmoniques: tuple[float, ...] = _CUIVRE[:5]) -> np.ndarray:
    """Un accord tenu ; chaque note est doublée un peu à côté, ce qui la fait vivre."""
    t = _t(seconds)
    son = np.zeros(t.size)
    for numero in accord:
        for ecart in (-0.05, 0.05):
            base = 2 * np.pi * 440 * 2 ** ((numero + ecart - 69) / 12) * t + ecart * 20
            son += sum(force * np.sin(base * rang) for rang, force in enumerate(harmoniques, start=1))
    return son / len(accord) / 2 * np.minimum(1, np.minimum(t, seconds - t) / attaque)


def _pose(bande: np.ndarray, at: float, son: np.ndarray, force: float = 1) -> None:
    start = round(at * RATE)
    fin = min(bande.size, start + son.size)
    bande[start:fin] += son[: fin - start] * force


def _niveau(bande: np.ndarray, crete: float = 0.8) -> np.ndarray:
    return bande / np.abs(bande).max() * crete


def _arpege(accords: list[tuple[int, ...]], pas: float, tours: int, chute: float = 2.5) -> np.ndarray:
    """Les accords égrenés note à note, chacun `tours` fois, sur une basse tenue."""
    bande = np.zeros(int(RATE * pas * tours * sum(len(a) for a in accords)))
    at = 0.0
    for accord in accords:
        duree = pas * tours * len(accord)
        _pose(bande, at, _note(accord[0] - 12, duree, 0.8), 0.6)
        for i in range(tours * len(accord)):
            _pose(bande, at + i * pas, _note(accord[i % len(accord)], pas * 2, chute), 0.5)
        at += duree
    return bande


def _bande_passante(son: np.ndarray, bas: float, haut: float) -> np.ndarray:
    spectre = np.fft.rfft(son)
    hertz = np.fft.rfftfreq(son.size, 1 / RATE)
    spectre[(hertz < bas) | (hertz > haut)] = 0
    return np.fft.irfft(spectre, son.size)


def _souffle(graine: int, seconds: float, bas: float, haut: float) -> np.ndarray:
    """Un bruit entre deux fréquences, dont la fin rejoint le début : il se répète sans raccord."""
    return _niveau(_bande_passante(np.random.default_rng(graine).normal(size=int(RATE * seconds)), bas, haut), 1)


def _fin_douce(bande: np.ndarray, seconds: float) -> np.ndarray:
    return bande * np.minimum(1, (bande.size - np.arange(bande.size)) / (seconds * RATE))


def _batterie(charleston: tuple[float, ...]) -> tuple[np.ndarray, np.ndarray]:
    """Une mesure de grosse caisse, une mesure de claquement et de charleston."""
    rng = np.random.default_rng(6)
    caisse, dessus = np.zeros(int(RATE * MESURE)), np.zeros(int(RATE * MESURE))
    t = _t(0.3)
    coup = np.sin(2 * np.pi * (50 * t + 8 * (1 - np.exp(-t * 30)))) * np.exp(-t * 11)
    clap = _bande_passante(rng.normal(size=t.size), 700, 9000) * np.exp(-t * 28) * 0.35
    t = _t(0.09)
    tss = _bande_passante(rng.normal(size=t.size), 6000, 20000) * np.exp(-t * 50) * 0.3
    for temps in range(4):
        _pose(caisse, temps * 0.5, coup)
        if temps % 2:
            _pose(dessus, temps * 0.5, clap)
        for decalage in charleston:
            _pose(dessus, (temps + decalage) * 0.5, tss)
    return caisse, dessus


TEMPO = 120
MESURE = 4 * 60 / TEMPO
_LA_MINEUR, _FA, _DO, _SOL = (57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)


# --- Son : les musiques d'un spectacle ---


def entree_public() -> bytes:
    """Une valse lente sur des accords tenus, 48 s."""
    accords = [(57, 60, 64, 67), (53, 57, 60, 64), (50, 53, 57, 60), (55, 59, 62, 65)]
    bande = np.zeros(RATE * 48)
    balai = _souffle(11, 0.4, 3000, 16000) * np.exp(-_t(0.4) * 14)
    for tour in range(2):
        for i, accord in enumerate(accords):
            at = (tour * 4 + i) * 6
            _pose(bande, at, _tenue(accord, 6.4, 0.8), 0.5)
            for mesure in range(4):
                debut = at + mesure * 1.5
                _pose(bande, debut, _note(accord[0] - 12, 1.4, 1.5), 0.55)
                for temps in (1, 2):
                    _pose(bande, debut + temps * 0.5, balai, 0.16)
                    for note in accord[1:]:
                        _pose(bande, debut + temps * 0.5, _note(note + 12, 0.8, 5), 0.13)
                chant = accord[(mesure * 3 + tour) % 4] + 24
                _pose(bande, debut + (0.5 if mesure % 2 else 0), _note(chant, 1.4, 2.2), 0.28)
    return _flac(_niveau(_fin_douce(bande, 3), 0.75), "Entrée du public")


def ouverture() -> bytes:
    """Timbales et cuivres qui montent, 30 s."""
    bande = np.zeros(RATE * 30)
    t = _t(1.2)
    timbale = np.sin(2 * np.pi * (73 * t + 2 * (1 - np.exp(-t * 20)))) * np.exp(-t * 4)
    accords = [(50, 57, 62, 65), (46, 53, 58, 62), (53, 60, 65, 69), (48, 55, 60, 64), (43, 55, 58, 62), (45, 57, 61, 64)]
    for i, accord in enumerate(accords):
        at, force = i * 4, 0.45 + 0.09 * i
        _pose(bande, at, _tenue(accord, 4.1, 0.25, _CUIVRE), force)
        for j, coup in enumerate((0, 0.5, 0.75, 1, 2, 3, 3.25, 3.5, 3.75)):
            _pose(bande, at + coup, timbale, force * (0.9 if j in (0, 3, 4) else 0.5))
        for j, coup in enumerate((1, 1.5, 2, 2.5, 3, 3.5)):
            _pose(bande, at + coup, _note(accord[1 + j % 3] + 12, 0.6, 3, _CUIVRE), force * 0.35)
    cymbale = _souffle(12, 5, 2500, 18000)
    _pose(bande, 22, cymbale[: 2 * RATE] * (_t(2) / 2) ** 3, 0.4)
    _pose(bande, 24, cymbale * np.exp(-_t(5) * 1.3), 0.45)
    _pose(bande, 24, _tenue((50, 57, 62, 66, 69, 74), 6, 0.03, _CUIVRE) * np.exp(-_t(6) * 0.35), 1.1)
    _pose(bande, 24, timbale, 1.2)
    return _flac(_niveau(_fin_douce(bande, 1.5), 0.85), "Ouverture")


def entracte() -> bytes:
    """Un swing léger : contrebasse qui marche, accords à contretemps, balais. 48 s."""
    accords = [(60, 64, 67, 71), (57, 60, 64, 67), (62, 65, 69, 72), (55, 59, 62, 65)]
    bande = np.zeros(RATE * 48)
    balai = _souffle(13, 0.25, 4000, 18000) * np.exp(-_t(0.25) * 22)
    chants = [(0, 2, 3), (1, 3), (0, 1, 2, 3), (2, 0)]
    for mesure in range(24):
        at, accord = mesure * 2, accords[mesure % 4]
        for temps, note in enumerate((accord[0], accord[1], accord[2], accord[0] + (-1 if mesure % 2 else 2))):
            _pose(bande, at + temps * 0.5, _note(note - 24, 0.48, 4, (1, 0.6, 0.35, 0.2, 0.1)), 0.6)
            _pose(bande, at + temps * 0.5, balai, 0.12)
            _pose(bande, at + temps * 0.5 + 0.33, balai, 0.2 if temps % 2 else 0.1)
        for contretemps in (0.33, 1.33):
            for note in accord:
                _pose(bande, at + contretemps, _note(note, 0.35, 8), 0.14)
        for i, rang in enumerate(chants[mesure % 4]):
            _pose(bande, at + i * 0.5 + (0.33 if i % 2 else 0), _note(accord[rang] + 12, 0.7, 4, (1, 0.2, 0.3, 0.05, 0.1)), 0.3)
    return _flac(_niveau(_fin_douce(bande, 3), 0.75), "Entracte")


def saluts() -> bytes:
    """Vif et en majeur, pour les rappels. 32 s."""
    caisse, dessus = _batterie((0.5,))
    bande = np.tile(caisse * 0.8 + dessus, 16)
    accords = [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)]
    chant = (12, 16, 19, 16, 24, 19, 16, 19)
    for mesure in range(16):
        at, accord = mesure * MESURE, accords[mesure % 4]
        for croche in range(8):
            _pose(bande, at + croche * 0.25, _note(accord[0] - 24, 0.22, 5, (1, 0.6, 0.3)), 0.4)
            if croche in (0, 3, 6):
                _pose(bande, at + croche * 0.25, _tenue(accord, 0.4, 0.01, _CUIVRE), 0.55)
            if mesure >= 4:
                hauteur = accord[0] + chant[(croche + mesure) % 8]
                _pose(bande, at + croche * 0.25, _note(hauteur, 0.3, 6, (1, 0.5, 0.3, 0.2, 0.1)), 0.22)
    return _flac(_niveau(_fin_douce(bande, 2), 0.8), "Saluts")


# --- Son : les ambiances, à répéter sans fin ---


def pluie(seconds: int = 24) -> bytes:
    """Un bruit adouci, et des gouttes plus proches."""
    rng = np.random.default_rng(2)
    bande = _souffle(2, seconds, 300, 12000) * 0.45
    goutte = np.exp(-_t(0.02) * 330) * np.sin(2 * np.pi * 1800 * _t(0.02))
    for at in rng.uniform(0, seconds - 0.05, size=seconds * 12):
        _pose(bande, at, goutte, rng.uniform(0.05, 0.25))
    return _flac(_niveau(bande, 0.6), "Pluie")


def mer() -> bytes:
    """Deux vagues qui se croisent, 16 s."""
    t = _t(16)
    ressac = (0.5 - 0.5 * np.cos(2 * np.pi * t / 8)) ** 2
    ecume = (0.5 - 0.5 * np.cos(2 * np.pi * (t + 2.5) / 16)) ** 3
    bande = _souffle(14, 16, 40, 900) * (0.25 + 0.75 * ressac) + _souffle(15, 16, 900, 9000) * 0.7 * ecume
    return _flac(_niveau(bande, 0.65), "Mer")


def foret() -> bytes:
    """Des feuilles, et trois oiseaux. 20 s."""
    rng = np.random.default_rng(16)
    t = _t(20)
    bande = _souffle(17, 20, 200, 5000) * 0.12 * (0.7 + 0.3 * np.sin(2 * np.pi * t / 10))
    for hauteur, appels in ((2600, 6), (3400, 7), (4300, 5)):
        for at in rng.uniform(0, 18, size=appels):
            duree = rng.uniform(0.08, 0.16)
            t = _t(duree)
            glisse = hauteur * (1 + 0.25 * np.sin(np.pi * t / duree * rng.choice([1, 2])))
            cri = np.sin(2 * np.pi * np.cumsum(glisse) / RATE) * np.sin(np.pi * t / duree) ** 2
            for fois in range(rng.integers(2, 6)):
                _pose(bande, at + fois * duree * 1.4, cri, 0.3)
    return _flac(_niveau(bande, 0.6), "Forêt")


def nuit() -> bytes:
    """Des grillons, 16 s."""
    bande = _souffle(18, 16, 80, 600) * 0.08
    for hauteur, periode, decalage in ((4400, 0.8, 0), (4900, 1.0, 0.35), (3900, 1.6, 0.6)):
        t = _t(0.36)
        cri = np.sin(2 * np.pi * hauteur * t) * np.maximum(0, np.sin(2 * np.pi * 25 * t)) * np.sin(np.pi * t / 0.36)
        for fois in range(round(16 / periode)):
            _pose(bande, fois * periode + decalage, cri, 0.3)
    return _flac(_niveau(bande, 0.45), "Nuit d'été")


# --- Son : les bruitages ---


def tonnerre() -> bytes:
    """Un craquement, puis un grondement qui s'éloigne."""
    t = _t(6)
    grave = _souffle(5, 6, 25, 160) * np.exp(-t * 0.7) * (0.7 + 0.3 * np.sin(2 * np.pi * 1.3 * t))
    craquement = _souffle(19, 6, 200, 7000) * np.exp(-t * 7)
    son = (grave + 0.6 * craquement) * np.minimum(1, np.minimum(t / 0.01, (6 - t) / 0.5))
    return _flac(_niveau(son, 0.9), "Tonnerre")


def porte() -> bytes:
    """Une porte qui grince, puis claque."""
    t = _t(1.3)
    hauteur = 320 + 180 * np.sin(2 * np.pi * 0.6 * t)
    grincement = np.sign(np.sin(2 * np.pi * np.cumsum(hauteur) / RATE)) * np.sin(np.pi * t / 1.3)
    bande = np.zeros(int(RATE * 2.5))
    _pose(bande, 0, _bande_passante(grincement, 300, 4000), 0.15)
    t = _t(0.8)
    bruit = np.random.default_rng(4).normal(size=t.size)
    _pose(bande, 1.5, np.sin(2 * np.pi * 70 * t) * np.exp(-t * 14) + 0.4 * bruit * np.exp(-t * 45))
    return _flac(_niveau(bande), "Porte")


def sonnette() -> bytes:
    """Un carillon de trois notes, deux fois : le public revient en salle. 6 s."""
    bande = np.zeros(RATE * 6)
    for tour in range(2):
        for i, note in enumerate((79, 76, 72)):
            _pose(bande, tour * 2.6 + i * 0.6, _note(note, 2, 2.2, (1, 0.1, 0.5, 0.05, 0.25, 0.02, 0.12)))
    return _flac(_niveau(bande, 0.7), "Sonnette")


def telephone() -> bytes:
    """Deux sonneries à l'ancienne, 5 s."""
    t = _t(1.6)
    trille = np.sign(np.sin(2 * np.pi * 20 * t)) * 0.5 + 0.5
    son = (np.sin(2 * np.pi * 1000 * t) + np.sin(2 * np.pi * 1350 * t) + 0.4 * np.sin(2 * np.pi * 2700 * t)) * (0.2 + 0.8 * trille)
    bande = np.zeros(RATE * 5)
    for at in (0, 3):
        _pose(bande, at, son * np.minimum(1, np.minimum(t / 0.01, (1.6 - t) / 0.3)))
    return _flac(_niveau(_bande_passante(bande, 300, 9000), 0.7), "Téléphone")


def applaudissements() -> bytes:
    """Une salle qui applaudit, puis s'arrête peu à peu. 9 s."""
    rng = np.random.default_rng(20)
    bande = np.zeros(RATE * 9)
    t = _t(0.05)
    mains = [
        _niveau(_bande_passante(rng.normal(size=t.size), bas, bas * 4) * np.exp(-t * 130), 1)
        for bas in rng.uniform(500, 1600, size=24)
    ]
    # La plupart au milieu, quelques-uns au début et à la fin.
    for at in rng.beta(1.6, 2.2, size=2600) * 8.8:
        _pose(bande, at, mains[rng.integers(len(mains))], rng.uniform(0.2, 1))
    return _flac(_niveau(bande, 0.85), "Applaudissements")


# --- DJ : deux morceaux au même tempo et sur les mêmes accords, bâtis pareil, pour se croiser ---


def _morceau(titre: str, basse: tuple, plaques: tuple, chant: tuple, charleston: tuple, timbre: tuple, chute: float) -> bytes:
    """40 mesures : 8 d'introduction, 8 de thème, 8 calmes, 4 de montée, 12 de final. 80 s.
    `basse`, `plaques`, `chant` : les doubles croches jouées ; dans `chant`, chacune avec sa hauteur."""
    accords = [_LA_MINEUR, _FA, _DO, _SOL]
    caisse, dessus = _batterie(charleston)
    double = MESURE / 16
    quatre = int(RATE * MESURE) * 4
    grave, nappe, melodie = (np.zeros(quatre + RATE) for _ in range(3))
    for mesure, accord in enumerate(accords):
        at = mesure * MESURE
        for pas in basse:
            octave = 12 if pas % 4 == 2 else 24
            _pose(grave, at + pas * double, _note(accord[0] - octave, 0.2, 6, (1, 0.7, 0.45, 0.3, 0.15)), 0.5)
        _pose(nappe, at, _tenue(tuple(n + 12 for n in accord), MESURE, 0.3), 0.35)
        for pas in plaques:
            for note in accord:
                _pose(nappe, at + pas * double, _note(note + 12, 0.45, chute, timbre), 0.16)
        for pas, hauteur in chant:
            _pose(melodie, at + pas * double, _note(accord[hauteur % 3] + 12 * (2 + hauteur // 3), 0.4, 6, timbre), 0.3)
            _pose(melodie, at + (pas + 3) * double, _note(accord[hauteur % 3] + 12 * (2 + hauteur // 3), 0.4, 7, timbre), 0.12)
    # Ce qui dépasse des quatre mesures passe au début : elles se répètent sans couper une note.
    for bande in (grave, nappe, melodie):
        bande[:RATE] += bande[quatre:]
    grave, nappe, melodie = grave[:quatre], nappe[:quatre], melodie[:quatre]
    # Le reste s'efface à chaque coup de grosse caisse : c'est ce qui fait « respirer » le morceau.
    pompe = np.tile(np.minimum(1, 0.25 + _t(0.5) / 0.28), 16)
    batterie = np.tile(caisse + dessus, 4)
    intro = np.tile(dessus, 4) * 0.7 + np.tile(caisse, 4)
    fond = (grave + nappe) * pompe
    montee = np.arange(quatre) / quatre
    souffle = _souffle(21, 4 * MESURE, 1500, 16000) * montee**2 * 0.5
    roulement = sum(
        np.roll(np.tile(dessus, 4), round(decalage * RATE)) for decalage in (0, 0.125, 0.25, 0.375)
    ) * montee**2 * 0.35
    parties = [
        intro, batterie + grave * pompe,
        batterie + fond, batterie + fond + melodie * pompe,
        nappe * 1.3, nappe * 1.3 + melodie * 0.8,
        nappe * (1.3 - montee * 0.4) + melodie * 0.8 + souffle + roulement,
        *[batterie * 1.05 + fond + melodie * pompe] * 3,
    ]
    return _flac(_niveau(np.concatenate(parties), 0.85), titre)


def morceau_1() -> bytes:
    """Grave et régulier."""
    return _morceau(
        "Minuit", (2, 4, 6, 10, 12, 14), (3, 6, 11), ((0, 0), (3, 2), (6, 1), (10, 2), (13, 3)),
        (0.5,), (1, 0.5, 0.35, 0.2, 0.15, 0.1), 5,
    )


def morceau_2() -> bytes:
    """Plus clair, un arpège qui tourne sans arrêt."""
    return _morceau(
        "Plein soleil", (0, 3, 6, 8, 11, 14), (0, 4, 7, 10, 12), tuple((p, (p * 5 // 2) % 6) for p in range(0, 16, 2)),
        (0.25, 0.5, 0.75), (1, 0.1, 0.5, 0.05, 0.3, 0.02, 0.15), 9,
    )


# --- Spectacle sur bande : une musique d'une minute, en quatre parties ---

ROUTE, FETE, RETOUR, FIN = 12, 28, 44, 56


def voyage() -> bytes:
    """Calme, puis un pas de marche, puis la fête, puis le calme et une note qui s'éteint."""
    bande = np.zeros(RATE * 60)
    accords = [_LA_MINEUR, _FA, _DO, _SOL]
    _pose(bande, 0, _arpege(accords, 0.5, 2), 0.7)
    caisse, dessus = _batterie((0.5,))
    vif = _arpege(accords, 1 / 3, 4, 4)  # 16 s, une mesure de 2 s tombe juste
    _pose(bande, ROUTE, vif)
    _pose(bande, ROUTE, np.tile(caisse, 8), 0.4)
    _pose(bande, FETE, vif, 1.2)
    _pose(bande, FETE, np.tile(caisse + dessus, 8), 0.9)
    _pose(bande, RETOUR, _arpege(accords, 0.5, 2), 0.7)
    for note in (45, 57, 60, 64):
        _pose(bande, FIN, _note(note, 4, 1), 0.4)
    return _flac(_niveau(bande), "Le voyage")
