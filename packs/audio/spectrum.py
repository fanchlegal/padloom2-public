"""Spectre d'un morceau de son : le niveau de chaque tiers d'octave, entre 0 et 1.

Séparé du lecteur (`engine.py`) parce que c'est le seul calcul non trivial qu'il fait, et
qu'on veut pouvoir le vérifier sans jouer de son. La FFT tourne dans la boucle de diffusion,
**jamais** dans le callback temps réel de PortAudio.

Le serveur mesure toujours la résolution fine ; c'est le widget qui décide sur combien de
colonnes l'afficher, en regroupant. Le protocole porte donc une mesure, pas une présentation.
"""

import math
import os

import numpy as np

# Tiers d'octave, de 22 Hz à 22 kHz : dix octaves, trois bandes par octave, 30 bandes.
# C'est la résolution normalisée d'un analyseur de spectre, et 30 se regroupe proprement en
# 1, 2, 3, 5, 6, 10 ou 15 colonnes.
BANDS_PER_OCTAVE = 3
OCTAVES = 10
LOWEST_HZ = 22.0
BAND_COUNT = BANDS_PER_OCTAVE * OCTAVES
BAND_EDGES_HZ: tuple[float, ...] = tuple(
    LOWEST_HZ * 2 ** (i / BANDS_PER_OCTAVE) for i in range(BAND_COUNT + 1)
)

# 4096 échantillons, soit ~10,8 Hz de résolution et 93 ms de son à 44,1 kHz. En dessous, les
# tiers d'octave du grave sont plus étroits qu'un point de la FFT et restent éteints en
# permanence ; bien au-dessus, la fenêtre est si longue qu'elle lisse les attaques.
WINDOW_FRAMES = 4096

# Deux réglages d'oreille, pas des vérités. Une musique réelle n'atteint jamais le plein
# niveau dans chaque bande (d'où un plancher en dB plutôt qu'une échelle linéaire), et son
# énergie décroît vers l'aigu d'environ 3 dB par octave (d'où l'inclinaison, sans laquelle un
# spectre de musique est un escalier descendant dont le haut ne bouge jamais). À retoucher sur
# du vrai matériel et du vrai répertoire.
#
# L'inclinaison est par OCTAVE, pas par bande : elle doit valoir la même chose quelle que soit
# la finesse de la mesure. Elle était par bande quand il y avait une bande par octave, ce qui
# marchait par coïncidence et aurait donné 9 dB par octave ici.
FLOOR_DB = max(1.0, float(os.environ.get("AUDIO_SPECTRUM_FLOOR_DB", "60")))
TILT_DB_PER_OCTAVE = float(os.environ.get("AUDIO_SPECTRUM_TILT_DB", "3"))


def band_levels(chunk, samplerate: int, volume: float = 1.0) -> list[float]:
    """Niveau 0-1 de chaque tiers d'octave, pour un morceau de signal mono ou multicanal."""
    if samplerate <= 0 or chunk is None or len(chunk) < 64:
        return [0.0] * BAND_COUNT
    mono = chunk.mean(axis=1) if getattr(chunk, "ndim", 1) > 1 else chunk
    frames = min(len(mono), WINDOW_FRAMES)
    magnitudes = np.abs(np.fft.rfft(mono[:frames] * np.hanning(frames))) / frames
    freqs = np.fft.rfftfreq(frames, 1.0 / samplerate)

    levels: list[float] = []
    for index, (low, high) in enumerate(zip(BAND_EDGES_HZ, BAND_EDGES_HZ[1:])):
        band = magnitudes[(freqs >= low) & (freqs < high)]
        if band.size:
            peak = float(band.max())
        elif low >= freqs[-1]:
            levels.append(0.0)  # bande au-delà de Nyquist : rien à y mesurer
            continue
        else:
            # Bande plus étroite qu'un point de la FFT (le grave) : on prend le point le plus
            # proche de son centre, plutôt que de la laisser éteinte en permanence.
            peak = float(magnitudes[int(np.abs(freqs - math.sqrt(low * high)).argmin())])
        # x4 : une FFT réelle ne porte que la moitié de l'amplitude, la fenêtre de Hann en
        # retire encore la moitié — un sinus pleine échelle rend donc environ 1,0.
        amplitude = peak * 4.0 * volume
        if amplitude <= 1e-6:
            levels.append(0.0)
            continue
        db = 20.0 * math.log10(amplitude) + (index / BANDS_PER_OCTAVE) * TILT_DB_PER_OCTAVE
        levels.append(round(min(1.0, max(0.0, (db + FLOOR_DB) / FLOOR_DB)), 3))
    return levels


def first_band(column: int, columns: int) -> int:
    """Première bande mesurée que couvre cette colonne. Un nombre de colonnes qui ne divise pas
    `BAND_COUNT` donne des groupes inégaux ; toutes les bandes sont couvertes, aucune deux fois."""
    return (column * BAND_COUNT) // columns


def group(levels: list[float], columns: int) -> list[float]:
    """Regroupe les bandes mesurées en `columns` colonnes d'affichage.

    Le niveau d'une colonne est le PLUS FORT de ses bandes, pas leur moyenne : une pointe étroite
    doit rester visible quand on regroupe, sinon regrouper revient à tout aplatir.

    Doublé en TypeScript dans `live.ts` pour les widgets — un widget ne peut pas appeler celui-ci,
    et six lignes en double coûtent moins cher qu'un aller-retour au serveur par image.
    """
    columns = max(1, min(BAND_COUNT, columns))
    out: list[float] = []
    for column in range(columns):
        start = first_band(column, columns)
        end = BAND_COUNT if column == columns - 1 else first_band(column + 1, columns)
        out.append(max((levels[k] if k < len(levels) else 0.0) for k in range(start, end)))
    return out
