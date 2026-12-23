"""Le chronomètre de représentation : un par projet, tenu par le serveur, que chaque écran lit.

On garde l'heure de départ, pas un temps qui avance : rien ne tourne entre deux lectures, et un
redémarrage du serveur en pleine représentation ne fait rien perdre.
"""

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import TypedDict

_logger = logging.getLogger("packs.base.chronometre")


class Run(TypedDict):
    depart: float | None  # heure du dernier démarrage ; None : arrêté
    avant: float  # secondes comptées avant ce démarrage


_runs: dict[str, Run] = {}  # par projet, en texte : ce sont les clés du JSON
_lock = threading.Lock()


def _file() -> Path | None:
    """À côté de la base. `None` si elle n'est pas un fichier : rien ne survit alors au redémarrage."""
    from db import engine

    name = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not name or name == ":memory:":
        return None
    return Path(name).resolve().parent / "chronometres.json"


def load() -> None:
    _runs.clear()
    file = _file()
    if file is None or not file.exists():
        return
    try:
        for project, run in json.loads(file.read_text()).items():
            depart = run["depart"]
            _runs[project] = {"depart": None if depart is None else float(depart), "avant": float(run["avant"])}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        _logger.warning("Chronomètres illisibles, repartis de zéro : %s", file, exc_info=True)


def _elapsed(run: Run) -> float:
    # ponytail: horloge murale, la seule qui survive à un redémarrage. Si on règle l'heure du serveur
    # en pleine représentation, le temps saute d'autant.
    return run["avant"] + (0.0 if run["depart"] is None else max(0.0, time.time() - run["depart"]))


def read(project_id: int | None) -> tuple[bool, float]:
    """(en marche, secondes écoulées)"""
    run = _runs.get(str(project_id), {"depart": None, "avant": 0.0})
    return run["depart"] is not None, _elapsed(run)


def act(project_id: int | None, action: str) -> None:
    """`start`, `stop` ou `reset`. Demander ce qui est déjà le cas ne change rien : deux écrans peuvent
    appuyer en même temps. `reset` est ignoré en marche, un écran en retard ne doit pas effacer un temps
    qui court. Prend effet même si le fichier ne peut pas être écrit (`OSError`, à signaler)."""
    key = str(project_id)
    with _lock:
        running, elapsed = read(project_id)
        if action == "start" and not running:
            _runs[key] = {"depart": time.time(), "avant": elapsed}
        elif action == "stop" and running:
            _runs[key] = {"depart": None, "avant": elapsed}
        elif action == "reset" and not running:
            _runs.pop(key, None)
        else:
            return
        file = _file()
        if file is None:
            return
        # Écrit à part puis renommé : une coupure de courant ne laisse pas un fichier à moitié écrit.
        draft = file.with_suffix(".tmp")
        draft.write_text(json.dumps(_runs))
        os.replace(draft, file)
