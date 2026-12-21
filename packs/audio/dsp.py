"""Filtres appliqués à une lecture en cours : passe-bas, passe-haut, égaliseur trois bandes.

Le geste visé est celui d'un étage de filtre de platine : un fader ouvert laisse passer tout le
son, et en le descendant on coupe — les aigus pour un passe-bas, le grave pour un passe-haut.
Le réglage va donc de 0 (fermé) à 1 (ouvert) dans les deux cas, pas en hertz : c'est ce qu'un
fader envoie déjà (`ctx["v"]`), et « en haut = rien n'est filtré » vaut pour les deux.

**Il n'y a pas de filtre passe-bande ici, et c'est volontaire** : un passe-bande, c'est un
passe-bas et un passe-haut en série. Les deux filtres sont indépendants et se cumulent, donc
poser les deux blocs sur le même groupe de lecture le construit à la main — avec les deux bords
réglables séparément, ce qu'un bloc passe-bande à un seul fader ne permettrait pas.

Le filtre tourne dans le callback temps réel, donc : jamais de boucle Python sur les
échantillons. `scipy.signal.sosfilt` est du C et garde son état entre deux blocs (`zi`), ce
qui est indispensable — un filtre récursif redémarré à chaque bloc craque à chaque bloc.
"""

import math

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

ORDER = 2  # 12 dB/octave : la pente d'un filtre de platine, et deux fois moins de calcul qu'un 4e ordre.
MIN_HZ = 20.0

# Au-dessus de ce réglage, le filtre est considéré ouvert et on ne filtre pas du tout : on rend
# le bloc d'échantillons tel quel. Sans ce court-circuit, un fader laissé en haut ferait tourner
# un filtre pour rien sur chaque lecture, et une coupure calculée près de Nyquist fait diverger
# la conception du filtre.
OPEN_ABOVE = 0.995

# Lissage du réglage, par bloc (~11 ms) : les coefficients ne sautent jamais d'un bloc à l'autre.
# Sans ça, un changement brusque (un bloc qui pose 0.2 d'un coup, pas un fader) claque, parce que
# l'état `zi` du filtre précédent n'a plus rien à voir avec les nouveaux coefficients. À 0,25 un
# saut complet se rattrape en ~50 ms : assez lent pour ne pas claquer, assez rapide pour ne pas
# se sentir sous le doigt.
#
# Effet de bord assumé : pendant cette rampe, les coefficients changent alors que le filtre
# porte encore l'état du réglage précédent — la sortie dépasse brièvement l'entrée (jusqu'à
# ~1,3 sur un sinus pleine échelle, mesuré, puis ça retombe à 1,0 en régime établi). C'est le
# comportement d'un filtre qu'on balaie, pas un défaut de conception ; un lissage plus lent le
# réduit sans le supprimer. Si ça s'entend sur du matériel déjà au taquet, c'est ce chiffre
# qu'on baisse.
SMOOTHING = 0.25


# Les sortes de filtre, dans l'ordre où elles s'appliquent quand plusieurs sont engagées, et le
# réglage où chacune ne fait rien : 1 (ouvert) pour les coupe-bandes, 0,5 (gain nul) pour l'EQ.
NEUTRAL = {"low": 1.0, "high": 1.0, "eq_low": 0.5, "eq_mid": 0.5, "eq_high": 0.5}
KINDS = tuple(NEUTRAL)

# Égaliseur trois bandes, celui d'une table de mixage DJ : un plateau dans le grave, une cloche
# dans le médium, un plateau dans l'aigu (filtres de l'« Audio EQ Cookbook » de R. Bristow-Johnson).
# Le bouton va de 0 à 1, 0,5 = son intact. En dessous on creuse jusqu'à EQ_CUT_DB — presque une
# coupure, le geste DJ qui fait « disparaître » le grave ; au-dessus on pousse jusqu'à EQ_BOOST_DB
# seulement, parce qu'il n'y a aucun limiteur derrière et que le son est souvent déjà près de 1.
# Asymétrique exprès (DEC-129).
EQ_CUT_DB = -24.0
EQ_BOOST_DB = 6.0
EQ_HZ = {"eq_low": 200.0, "eq_mid": 1000.0, "eq_high": 4000.0}
EQ_MID_Q = 0.7  # cloche large : un médium de DJ prend toute la voix, pas une fréquence


def eq_gain_db(position: float) -> float:
    """Bouton 0-1 -> gain en dB : 0 -> EQ_CUT_DB, 0,5 -> 0, 1 -> EQ_BOOST_DB, linéaire de chaque côté."""
    position = min(1.0, max(0.0, position))
    if position < 0.5:
        return (0.5 - position) * 2 * EQ_CUT_DB
    return (position - 0.5) * 2 * EQ_BOOST_DB


def _design_eq(kind: str, position: float, samplerate: int) -> np.ndarray:
    """Un biquad du cookbook, rendu sous forme `sos` (1 section) pour passer dans le même `sosfilt`."""
    a = 10 ** (eq_gain_db(position) / 40)
    w0 = 2 * math.pi * min(EQ_HZ[kind], samplerate * 0.45) / samplerate
    cos, sin = math.cos(w0), math.sin(w0)
    if kind == "eq_mid":
        alpha = sin / (2 * EQ_MID_Q)
        b = (1 + alpha * a, -2 * cos, 1 - alpha * a)
        den = (1 + alpha / a, -2 * cos, 1 - alpha / a)
    else:
        k = 2 * math.sqrt(a) * sin / math.sqrt(2)  # 2·√A·alpha, pente de plateau S = 1
        sign = 1 if kind == "eq_low" else -1  # le plateau aigu est le miroir du grave
        b = (
            a * ((a + 1) - sign * (a - 1) * cos + k),
            sign * 2 * a * ((a - 1) - sign * (a + 1) * cos),
            a * ((a + 1) - sign * (a - 1) * cos - k),
        )
        den = (
            (a + 1) + sign * (a - 1) * cos + k,
            -sign * 2 * ((a - 1) + sign * (a + 1) * cos),
            (a + 1) + sign * (a - 1) * cos - k,
        )
    return np.array([[*b, *den]]) / den[0]


def cutoff_hz(position: float, samplerate: int) -> float:
    """Réglage 0-1 -> fréquence de coupure d'un passe-bas. Logarithmique, parce que l'oreille
    l'est : sinon la moitié basse du fader ne ferait rien d'audible et tout se jouerait dans les
    derniers pour cent."""
    top = max(MIN_HZ * 2, min(20000.0, samplerate * 0.45))
    return MIN_HZ * (top / MIN_HZ) ** min(1.0, max(0.0, position))


def _design(kind: str, position: float, samplerate: int) -> np.ndarray:
    if kind in EQ_HZ:
        return _design_eq(kind, position, samplerate)
    # Un passe-haut est le miroir d'un passe-bas : ouvert (position 1), sa coupure est en BAS du
    # spectre et il ne retire rien ; fermé, elle remonte et mange le grave. D'où le `1 - position`,
    # qui garde à « en haut = rien n'est filtré » le même sens pour les deux blocs.
    opening = position if kind == "low" else 1.0 - position
    return butter(ORDER, cutoff_hz(opening, samplerate), btype=kind, fs=samplerate, output="sos")


def _is_neutral(kind: str, position: float) -> bool:
    # Même marge que `OPEN_ABOVE` autour du réglage neutre de chaque sorte : un fader laissé en
    # haut, ou un bouton d'EQ laissé au milieu, ne fait tourner aucun filtre.
    return abs(position - NEUTRAL[kind]) < 1.0 - OPEN_ABOVE


def apply_once(chunk: np.ndarray, samplerate: int, positions: dict[str, float]) -> np.ndarray:
    """Filtre un morceau isolé, en repartant d'un état vide. Pour l'affichage (le spectre montre
    ce qu'on entend, pas ce qu'il y a dans le fichier), jamais pour le son lui-même — d'un appel
    à l'autre l'état est perdu, ce qui s'entendrait."""
    for kind in KINDS:
        position = positions.get(kind, NEUTRAL[kind])
        if _is_neutral(kind, position) or len(chunk) < 8:
            continue
        chunk = sosfilt(_design(kind, position, samplerate), chunk, axis=0).astype(chunk.dtype, copy=False)
    return chunk


class Filter:
    """L'état d'UN filtre d'UNE lecture : son réglage lissé, ses coefficients, et la mémoire du
    filtre (`zi`) qui doit traverser les blocs. Vit dans le callback, n'en sort pas.

    `kind` est un paramètre de code, pas un champ d'interface : chaque sorte de filtre a son
    propre bloc, avec son propre nom. Une brique ne change jamais de métier selon un réglage."""

    def __init__(self, samplerate: int, channels: int, kind: str = "low") -> None:
        assert kind in KINDS, kind
        self._kind = kind
        self._samplerate = samplerate
        self._channels = channels
        self.position = NEUTRAL[kind]  # tant qu'on n'y touche pas, rien n'est filtré
        self._sos: np.ndarray | None = None
        self._designed_at = -1.0
        self._zi: np.ndarray | None = None

    def process(self, chunk: np.ndarray, target: float) -> np.ndarray:
        """Rend le bloc filtré, ou le bloc tel quel si le filtre est ouvert. Appelé depuis le
        thread audio : pas d'allocation évitable, pas de boucle Python sur les échantillons."""
        target = min(1.0, max(0.0, target))
        if _is_neutral(self._kind, self.position) and _is_neutral(self._kind, target):
            self._zi = None  # rien ne traverse : la mémoire du filtre n'a plus de sens
            return chunk
        self.position += (target - self.position) * SMOOTHING

        if self._sos is None or abs(self.position - self._designed_at) > 1e-3:
            self._sos = _design(self._kind, self.position, self._samplerate)
            self._designed_at = self.position
        if self._zi is None:
            shape = (self._sos.shape[0], 2) if chunk.ndim == 1 else (self._sos.shape[0], 2, self._channels)
            self._zi = np.zeros(shape)

        filtered, self._zi = sosfilt(self._sos, chunk, axis=0, zi=self._zi)
        return filtered.astype(chunk.dtype, copy=False)


# ── Lignes à retard : delay, reverb ─────────────────────────────────────────
#
# Tout ce qui suit tourne dans le callback temps réel, donc la même règle que les filtres :
# jamais de boucle Python sur les échantillons. Un retard se vectorise très bien — on lit une
# tranche du tampon, on en réécrit une autre — À CONDITION de ne jamais franchir la fin du
# tampon dans une même tranche. D'où `_Line`, qui découpe le bloc autant de fois qu'il faut :
# quelques tours de boucle par bloc, pas quelques centaines.

MIX_MIN = 0.005  # en dessous, l'effet est court-circuité : inutile de faire tourner une reverb à zéro
MAX_FEEDBACK = 0.95  # au-delà, une ligne à retard part en larsen et ne redescend jamais


class _Line:
    """Une ligne à retard de `frames` échantillons. Le tampon est alloué au premier bloc reçu,
    à la forme de ce bloc (mono ou multicanal) — le lecteur ne la connaît pas d'avance."""

    def __init__(self, frames: int) -> None:
        self.frames = max(1, int(frames))
        self._buf: np.ndarray | None = None
        self._pos = 0

    def process(self, chunk: np.ndarray, combine) -> np.ndarray:
        """Parcourt `chunk` par tranches qui ne franchissent jamais la fin du tampon, et appelle
        `combine(entrée, retardé) -> (sortie, à_stocker)` sur chacune."""
        if self._buf is None or self._buf.shape[1:] != chunk.shape[1:]:
            self._buf = np.zeros((self.frames, *chunk.shape[1:]), dtype="float32")
            self._pos = 0
        out = np.empty_like(chunk)
        done = 0
        while done < len(chunk):
            take = min(len(chunk) - done, self.frames - self._pos)
            entry = chunk[done : done + take]
            # `.copy()` : on va réécrire cette même tranche juste après.
            delayed = self._buf[self._pos : self._pos + take].copy()
            result, store = combine(entry, delayed)
            out[done : done + take] = result
            self._buf[self._pos : self._pos + take] = store
            self._pos = (self._pos + take) % self.frames
            done += take
        return out


# Coefficient maximal de l'amortisseur. Il est petit exprès : ce filtre est traversé à CHAQUE
# tour de boucle, soit ~35 fois par seconde, donc la moindre perte se multiplie par 35. Une
# première version utilisait un Butterworth d'ordre 1 : 4 dB de perte par tour, soit -156 dB/s,
# contre -40 dB/s pour la réinjection elle-même. L'amortissement faisait donc toute la
# décroissance, écrasait le réglage de taille, et la queue s'effondrait avant d'être audible.
DAMPING_MAX = 0.4


class _Damping:
    """L'amortissement dans la boucle d'un peigne : ce qui fait qu'une queue de reverb perd ses
    aigus en s'éteignant, comme une vraie pièce.

    Un moyenneur à un pôle — `y = (1-d)·x + d·y⁻¹` — à gain unitaire en continu, donc très peu
    de perte large bande : 1 dB par tour à mi-course, contre 4 pour un Butterworth. C'est celui
    de Freeverb, et à 0 c'est un court-circuit exact.

    Récursif par échantillon, donc `lfilter` (du C) avec un état qui traverse les blocs — jamais
    une boucle Python."""

    def __init__(self, _samplerate: int) -> None:
        self._coefficient = -1.0
        self._zi: np.ndarray | None = None

    def process(self, chunk: np.ndarray, amount: float) -> np.ndarray:
        coefficient = min(1.0, max(0.0, amount)) * DAMPING_MAX
        if coefficient <= 0.0:
            return chunk
        if self._zi is None or self._zi.shape[1:] != chunk.shape[1:] or coefficient != self._coefficient:
            self._zi = np.zeros((1, *chunk.shape[1:]))
            self._coefficient = coefficient
        filtered, self._zi = lfilter(
            [1.0 - coefficient], [1.0, -coefficient], chunk, axis=0, zi=self._zi
        )
        return filtered.astype("float32", copy=False)


class Delay:
    """Un écho répété. Le son sec passe toujours en entier : `mix` ajoute les répétitions par
    dessus, comme un départ auxiliaire sur une console — pas un fondu entre sec et traité."""

    def __init__(self, samplerate: int) -> None:
        self._samplerate = samplerate
        self._line: _Line | None = None

    def process(self, chunk: np.ndarray, mix: float, time_ms: float, feedback: float) -> np.ndarray:
        if mix <= MIX_MIN:
            self._line = None  # rien ne sort : on n'entretient pas une queue que personne n'entend
            return chunk
        frames = max(1, int(self._samplerate * max(1.0, time_ms) / 1000.0))
        if self._line is None or self._line.frames != frames:
            self._line = _Line(frames)
        gain = min(MAX_FEEDBACK, max(0.0, feedback))
        wet = self._line.process(chunk, lambda x, d: (d, x + d * gain))
        return chunk + wet * min(1.0, max(0.0, mix))


# Longueurs des lignes d'une reverb de Schroeder, en échantillons à 44,1 kHz — des nombres
# premiers entre eux pour que les répétitions ne se superposent pas en un écho net. Le réseau
# complet de Freeverb (huit peignes, quatre passe-tout), mis à l'échelle du samplerate réel.
# Huit peignes et pas quatre : la densité de la queue fait autant pour l'audibilité que son
# niveau, et quatre donnaient une queue clairsemée qui disparaissait sous la musique.
_COMB_FRAMES = (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617)
_ALLPASS_FRAMES = (556, 441, 341, 225)
_ALLPASS_GAIN = 0.5

# Le son sec traverse en entier, donc l'entrée du réseau est atténuée.
#
# Calé à la mesure, faute de pouvoir écouter — et recalé après que François n'ait « pas entendu de
# différence ». La bonne mesure n'est pas la valeur efficace du traité sur du son continu (une
# reverb ajoutée à du bruit ne change presque pas son niveau efficace) mais **le niveau de la queue
# après que le son s'est arrêté**, relatif au son sec. C'est ça qu'on entend.
#
# À 0,12, sur un burst de 150 ms suivi de silence : queue à -8 dB après 50 ms, -16 dB après 200 ms
# (taille 0,6) ou -11 dB (taille 0,9). Sur musique continue, traité/sec de 0,48 à 0,63 en valeur
# efficace, pic total 0,99 sur un signal déjà à 0,95. À 0,2 le pic passait à 1,14.
_REVERB_INPUT_GAIN = 0.12


class Reverb:
    """Une reverb de Schroeder : quatre peignes réinjectés en parallèle, amortis dans leur boucle,
    puis deux passe-tout en série qui cassent la régularité des répétitions.

    C'est la structure classique, pas un modèle de salle : `size` règle la longueur de la queue
    et `damping` la vitesse à laquelle elle perd ses aigus. **Ça se cale à l'oreille** — aucune
    valeur n'est juste dans l'absolu.

    Ce qui rend une reverb audible, c'est que sa queue **persiste** après l'arrêt du son, pas
    qu'elle soit forte pendant. Les deux réglages qui décident de ça sont `_REVERB_INPUT_GAIN` et
    `DAMPING_MAX` ; les commentaires au-dessus de chacun disent ce qui a été mesuré."""

    def __init__(self, samplerate: int) -> None:
        scale = samplerate / 44100.0
        self._combs = [(_Line(int(f * scale)), _Damping(samplerate)) for f in _COMB_FRAMES]
        self._allpasses = [_Line(int(f * scale)) for f in _ALLPASS_FRAMES]

    def process(self, chunk: np.ndarray, mix: float, size: float, damping: float) -> np.ndarray:
        if mix <= MIX_MIN:
            return chunk
        size = min(1.0, max(0.0, size))
        damping = min(1.0, max(0.0, damping))
        feedback = 0.70 + 0.28 * size  # 0,70 à 0,98 : de la petite pièce à la grande salle

        fed = chunk * _REVERB_INPUT_GAIN
        wet = np.zeros_like(fed)
        for line, damp in self._combs:
            wet = wet + line.process(fed, lambda x, d: (d, x + damp.process(d, damping) * feedback))
        # Racine du nombre de peignes, pas le nombre : leurs sorties sont décorrélées, donc leurs
        # énergies s'additionnent, pas leurs amplitudes. Diviser par huit atténuerait trop.
        wet /= math.sqrt(len(self._combs))
        for line in self._allpasses:
            wet = line.process(
                wet, lambda x, d: (d - x * _ALLPASS_GAIN, x + d * _ALLPASS_GAIN)
            )
        return chunk + wet * min(1.0, max(0.0, mix))
