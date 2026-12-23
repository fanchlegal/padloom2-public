"""Un passage d'un fichier son : ses bornes, son nombre de lectures, et la jonction d'une lecture à la
suivante. Calculé une fois, avant que le son ne sorte : le callback temps réel n'a plus qu'à recopier.
"""

from dataclasses import dataclass

import numpy as np

from .resample import AFTER

# Durée de la jonction entre deux lectures, et des fondus qui évitent un claquement au départ et à la fin.
EDGE_SECONDS = 0.005
# En dessous on n'entend qu'un bourdonnement, et le callback passerait son temps à revenir au début.
MIN_SECONDS = 0.05


class InvalidExcerptError(ValueError):
    pass


def _seconds(value: float) -> str:
    return f"{round(value, 3):g} s".replace(".", ",")


@dataclass(frozen=True)
class Excerpt:
    start: float = 0.0
    end: float | None = None  # None = la fin du fichier
    plays: float = 1  # 0 = sans fin

    def bounds(self, total_frames: int, samplerate: int) -> tuple[int, int]:
        """(premier échantillon, dernier exclu). Lève `InvalidExcerptError` si rien ne pourrait en sortir."""
        duration = total_frames / samplerate
        start = max(0.0, self.start)
        if self.plays < 0 or self.plays != int(self.plays):
            raise InvalidExcerptError("Le nombre de lectures doit être un nombre entier, ou 0 pour jouer sans fin")
        if start >= duration:
            raise InvalidExcerptError(
                f"Le début ({_seconds(start)}) est après la fin du fichier, qui dure {_seconds(duration)}"
            )
        if self.end is not None and self.end <= start:
            raise InvalidExcerptError(f"La fin ({_seconds(self.end)}) doit être après le début ({_seconds(start)})")
        end = duration if self.end is None else min(self.end, duration)
        if end - start < MIN_SECONDS:
            raise InvalidExcerptError(
                f"Le passage dure {_seconds(end - start)} : il en faut au moins {_seconds(MIN_SECONDS)}"
            )
        return round(start * samplerate), round(end * samplerate)


class Edge:
    """Les dernières millisecondes d'une lecture : `join` si une autre suit, `fall` si c'est la dernière.

    La jonction glisse de la fin du passage vers son début joué à l'envers, qui finit donc exactement sur
    le premier échantillon : ni saut, ni trou, ni décalage. Le début, lui, est joué tel quel, avec son
    attaque."""

    def __init__(self, data: np.ndarray, first: int, last: int, samplerate: int) -> None:
        self.frames = max(1, round(EDGE_SECONDS * samplerate))
        self.start = last - self.frames
        rise = (np.arange(1, self.frames + 1, dtype="float32") / self.frames).reshape(-1, 1)
        self.fall = 1 - rise
        slope = rise if data.ndim > 1 else rise[:, 0]
        self.join = data[self.start : last] * (1 - slope) + data[first : first + self.frames][::-1] * slope
        # La même jonction, suivie du début du passage : ce que lit une lecture ralentie ou accélérée.
        self.seam = (self.start, np.concatenate([self.join, data[first : first + AFTER]]))

    def within(self, position: int, take: int) -> slice | None:
        """La part de cette zone que couvrent les `take` échantillons lus à `position` (les derniers lus)."""
        stop = position + take - self.start
        return slice(max(0, position - self.start), stop) if stop > 0 else None

    def falling(self, position: float, speed: float, frames: int) -> np.ndarray:
        """La descente finale à une autre vitesse : `fall`, lue à des positions à virgule."""
        at = position + speed * np.arange(frames) - self.start
        return np.clip(1 - (at + 1) / self.frames, 0, 1).astype("float32").reshape(-1, 1)
