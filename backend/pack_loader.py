"""Chargement des packs — cf. CAHIER_DES_CHARGES.md §3.2.

Un pack est **un dossier qu'on glob** : `packs/<nom>/`. Pas de manifeste, pas de version,
pas d'installeur, pas de résolution de dépendances. C'est le même principe que
`blocks/library.py` pour les blocs (DEC-15), étendu à ce qu'un domaine apporte d'autre.

Deux conventions, pas une de plus :

- `packs/<nom>/blocks/*.py` — un fichier = un bloc, globé par `blocks/library.py`.
- `packs/<nom>/__init__.py` peut définir `setup(app)` — appelé une fois à la construction de
  l'application. C'est là que le pack enregistre ses types d'entités, ses kinds de Device,
  son routeur, son arrêt d'urgence et ses helpers `pl`. Un seul point d'entrée plutôt qu'une
  convention par sorte de déclaration.
- Il peut aussi définir `start()` / `stop()` — appelés à l'ouverture et à la fermeture du
  serveur, pour ce qui a besoin d'une boucle asyncio vivante (écoute d'un port MIDI, serveur
  OSC). Le noyau ne sait pas ce qu'il y a à démarrer, il demande.

Supprimer un dossier de pack retire proprement tout ce qu'il apportait : le noyau ne le
nomme nulle part.
"""

import importlib
import inspect
import logging
import sys
from pathlib import Path

PACKS_DIR = Path(__file__).resolve().parent.parent / "packs"

# Rend `packs/` importable (`import packs.dmx`). Fait à l'import du module, pas dans `load()` :
# les modules du noyau qui importent un pack le font au chargement, avant que `load()` ne
# tourne. Les deux points d'entrée — `main.py` et le conftest des tests — importent donc ce
# module en premier.
_ROOT = str(PACKS_DIR.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

_logger = logging.getLogger("padloom2.packs")
_loaded: dict[str, object] = {}

# Le pack dont on exécute `setup()` en ce moment. Sert à estampiller ce qu'il déclare sans
# qu'il ait à se nommer lui-même — c'est le chargeur qui sait, pas le pack. `None` hors d'un
# setup : ce que le noyau déclare lui-même (les kinds `device`, `view`, `widget`) n'appartient
# à aucun pack, et n'est donc jamais masquable.
_current_pack: str | None = None


def current_pack() -> str | None:
    return _current_pack


def pack_dirs() -> list[Path]:
    if not PACKS_DIR.is_dir():
        return []
    return sorted(p for p in PACKS_DIR.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))


def block_dirs() -> list[Path]:
    """Les dossiers de blocs de tous les packs, pour `blocks/library.py`."""
    return [p / "blocks" for p in pack_dirs() if (p / "blocks").is_dir()]


def load(app=None) -> list[str]:
    """Importe chaque pack et appelle son `setup(app)` s'il en a un. Renvoie les erreurs
    rencontrées : un pack cassé ne doit pas empêcher les autres de tourner — même
    garde-fou que pour un fichier de bloc invalide (DEC-15), pour la même raison (un
    spectacle en cours ne doit pas s'arrêter parce qu'un pack inutilisé est en faute)."""
    errors: list[str] = []
    for directory in pack_dirs():
        name = directory.name
        try:
            module = importlib.import_module(f"packs.{name}")
        except Exception as exc:
            errors.append(f"pack « {name} » : import impossible — {exc}")
            continue
        _loaded[name] = module
        setup = getattr(module, "setup", None)
        if setup is None:
            continue
        global _current_pack
        _current_pack = name
        try:
            setup(app)
        except Exception as exc:
            errors.append(f"pack « {name} » : setup() a échoué — {exc}")
        finally:
            _current_pack = None
    return errors


def loaded() -> list[str]:
    return sorted(_loaded)


async def startup() -> None:
    """Démarre ce que chaque pack a besoin de démarrer. Une erreur est signalée mais n'empêche
    pas les autres packs de démarrer — un port MIDI absent ne doit pas priver de l'audio."""
    for name, module in _loaded.items():
        start = getattr(module, "start", None)
        if start is None:
            continue
        try:
            await start()
        except Exception:
            _logger.exception("pack « %s » : start() a échoué", name)


async def shutdown() -> None:
    for name, module in reversed(list(_loaded.items())):
        stop = getattr(module, "stop", None)
        if stop is None:
            continue
        try:
            result = stop()
            if inspect.isawaitable(result):
                await result
        except Exception:
            _logger.exception("pack « %s » : stop() a échoué", name)
