"""Le niveau PERÇU d'un fichier son, en LUFS (norme UIT-R BS.1770-4, celle de l'EBU R128), et ce qu'il faut
lui ajouter ou retirer pour l'amener au niveau commun.

La crête ne dit rien du niveau entendu : un claquement de porte et une musique très compressée ont la même.
La norme pondère le signal comme l'oreille, le découpe en blocs de 400 ms et ne garde que ceux où il se passe
quelque chose : les silences autour d'un bruitage ne comptent pas.
"""

import math
import time
from dataclasses import dataclass

import numpy as np

# Le niveau commun (référence de ReplayGain 2). Fixe : ajouter un son au projet ne change pas la correction
# des autres. Assez bas pour que la plupart des sons faibles puissent le rejoindre sans saturer.
TARGET_LUFS = -18.0
# Jusqu'où un son renforcé peut monter : 1 dB de marge, la forme d'onde reconstruite par la carte son passant
# un peu au-dessus des échantillons.
CEILING_DB = -1.0
# En dessous, la différence ne s'entend pas : rien à proposer.
MIN_GAIN_DB = 0.5

_STEPS_PER_BLOCK = 4  # blocs de 400 ms, un tous les 100 ms


@dataclass(frozen=True)
class Loudness:
    lufs: float | None  # None = du silence, il n'y a rien à mesurer
    peak_db: float


def _db(ratio: float) -> float:
    return 20 * math.log10(ratio) if ratio > 0 else -math.inf


def _weighting(samplerate: int) -> np.ndarray:
    """Les deux filtres de la norme (l'effet de la tête, puis la coupure du grave), recalculés pour cette
    fréquence d'échantillonnage : la norme ne les donne qu'à 48 kHz."""
    k = math.tan(math.pi * 1681.974450955533 / samplerate)
    q = 0.7071752369554196
    high = 10 ** (3.999843853973347 / 20)
    band = high**0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = [
        (high + band * k / q + k * k) / a0, 2 * (k * k - high) / a0, (high - band * k / q + k * k) / a0,
        1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0,
    ]  # fmt: skip
    k = math.tan(math.pi * 38.13547087602444 / samplerate)
    q = 0.5003270373238773
    a0 = 1 + k / q + k * k
    return np.array([shelf, [1.0, -2.0, 1.0, 1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0]])


def _gated(steps: np.ndarray) -> float | None:
    """La moyenne des blocs qui comptent : au-dessus de -70 LUFS, puis à moins de 10 dB de cette moyenne."""

    def lufs(power: np.ndarray) -> np.ndarray:
        return -0.691 + 10 * np.log10(np.maximum(power, 1e-30))

    if len(steps) < _STEPS_PER_BLOCK:  # plus court qu'un bloc : complété par du silence
        steps = np.pad(steps, (0, _STEPS_PER_BLOCK - len(steps)))
    blocks = np.convolve(steps, np.ones(_STEPS_PER_BLOCK) / _STEPS_PER_BLOCK, "valid")
    blocks = blocks[lufs(blocks) > -70]
    if not len(blocks):
        return None
    blocks = blocks[lufs(blocks) > lufs(blocks.mean()) - 10]
    return float(lufs(blocks.mean()))


def measure(path: str) -> Loudness:
    """Lit le fichier dixième de seconde par dixième de seconde, sans jamais le garder entier : une heure de
    son ne prend pas de mémoire. Bloquant, à appeler hors de la boucle asyncio."""
    import soundfile as sf
    from scipy.signal import sosfilt

    steps: list[float] = []
    peak = 0.0
    with sf.SoundFile(path) as sound:
        sos = _weighting(sound.samplerate)
        state = np.zeros((len(sos), 2, sound.channels))
        step = max(1, round(sound.samplerate / 10))
        # Un son mono sort des deux enceintes : à l'oreille, c'est un stéréo aux deux côtés pareils.
        sides = 2 if sound.channels == 1 else 1
        while len(chunk := sound.read(step * 10, dtype="float64", always_2d=True)):
            peak = max(peak, float(chunk.max()), -float(chunk.min()))
            weighted, state = sosfilt(sos, chunk, axis=0, zi=state)
            power = (weighted * weighted).sum(axis=1) * sides
            # Le dernier dixième, incomplet, compte comme s'il finissait dans le silence.
            power = np.pad(power, (0, -len(power) % step))
            steps.extend(power.reshape(-1, step).mean(axis=1))
            time.sleep(0.001)  # laisse passer le son et la lumière en cours
    return Loudness(_gated(np.array(steps)), _db(peak))


def proposed_gain(sound: Loudness) -> float:
    """Les décibels à ajouter ou à retirer (0 = laisser tel quel). Un son n'est jamais renforcé au-delà du
    plafond : il reste alors plus faible que les autres."""
    if sound.lufs is None:
        return 0.0
    gain = TARGET_LUFS - sound.lufs
    if gain > 0:
        gain = min(gain, max(0.0, CEILING_DB - sound.peak_db))
    gain = math.floor(gain * 10) / 10  # vers le bas : jamais au-delà du plafond
    return gain if abs(gain) >= MIN_GAIN_DB else 0.0


def apply(data: np.ndarray, gain_db: float) -> None:
    """Corrige sur place des échantillons qui viennent d'être décodés. Revérifie le plafond sur le son
    lui-même : la correction peut venir d'un projet importé, ou avoir été écrite à la main."""
    factor = 10 ** (gain_db / 20)
    if factor > 1 and data.size:
        peak = max(float(data.max()), -float(data.min()))
        if peak > 0:
            factor = min(factor, max(1.0, 10 ** (CEILING_DB / 20) / peak))
    data.flags.writeable = True  # partagé dès qu'il est en cache, pas encore ici
    data *= np.asarray(factor, dtype=data.dtype)
    data.flags.writeable = False
