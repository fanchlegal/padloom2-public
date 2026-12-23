"""La sortie son choisie : une pour tout l'ordinateur, gardée d'un démarrage à l'autre.

Elle est notée à côté de la base, par son NOM : les numéros de PortAudio changent quand on branche ou
débranche un appareil. Absente, le son sort par la sortie par défaut, et le choix n'est pas oublié :
l'appareil rebranché, il reprend au démarrage suivant.
"""

import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import TypedDict

_logger = logging.getLogger("padloom2.audio")


class Choice(TypedDict):
    name: str
    api: str  # sous Windows, un même appareil est listé une fois par système audio (MME, WASAPI…)


_choice: Choice | None = None  # None : la sortie par défaut du système
_lock = threading.Lock()


class UnknownOutput(ValueError):
    pass


def _file() -> Path | None:
    """À côté de la base. `None` si elle n'est pas un fichier : rien ne survit alors au redémarrage."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve().parent / "sortie-audio.json"


def load() -> None:
    global _choice
    _choice = None
    file = _file()
    if file is None or not file.exists():
        return
    try:
        saved = json.loads(file.read_text(encoding="utf-8"))
        _choice = {"name": str(saved["name"]), "api": str(saved["api"])}
    except (OSError, ValueError, TypeError, KeyError):
        _logger.warning("Sortie son choisie illisible, retour à celle par défaut : %s", file, exc_info=True)


def devices() -> list[dict]:
    import sounddevice as sd

    default = sd.default.device[1]
    apis = sd.query_hostapis()
    return [
        {"index": i, "name": d["name"], "api": apis[d["hostapi"]]["name"], "is_default": i == default}
        for i, d in enumerate(sd.query_devices())
        if d["max_output_channels"] > 0
    ]


def _bare(name: str) -> str:
    """Sous Linux, le nom contient le numéro de la carte, « USB Audio: - (hw:1,0) », qui change aussi."""
    return re.sub(r"\s*\(hw:\d+,\d+\)", "", name)


def index() -> int | None:
    """Le numéro qu'a en ce moment la sortie choisie. `None` : aucun choix, ou appareil absent ; le son
    sort alors par la sortie par défaut.

    ponytail: deux appareils du même nom ne se distinguent pas, le premier est pris."""
    if _choice is None:
        return None
    found = devices()
    for same in (
        lambda d: d["name"] == _choice["name"] and d["api"] == _choice["api"],
        lambda d: _bare(d["name"]) == _bare(_choice["name"]) and d["api"] == _choice["api"],
        lambda d: d["name"] == _choice["name"],
    ):
        for device in found:
            if same(device):
                return device["index"]
    return None


def missing() -> str | None:
    """Le nom de la sortie choisie si elle n'est pas là."""
    choice = _choice
    return choice["name"] if choice is not None and index() is None else None


def choose(number: int | None) -> None:
    """Prend effet dès la lecture suivante, même si le fichier ne peut pas être écrit (`OSError`, à signaler)."""
    global _choice
    choice: Choice | None = None
    if number is not None:
        device = next((d for d in devices() if d["index"] == number), None)
        if device is None:
            raise UnknownOutput("Cette sortie n'est plus là : recharge la page")
        choice = {"name": device["name"], "api": device["api"]}
    with _lock:
        _choice = choice
        file = _file()
        if file is None:
            return
        if choice is None:
            file.unlink(missing_ok=True)
            return
        # Écrit à part puis renommé : une coupure de courant ne laisse pas un fichier à moitié écrit.
        draft = file.with_suffix(".tmp")
        draft.write_text(json.dumps(choice, ensure_ascii=False), encoding="utf-8")
        os.replace(draft, file)
