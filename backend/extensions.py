"""Par où un pack se branche au noyau — et il n'y a rien d'autre.

Deux mécanismes, pas un de plus :

**1. Un bus d'événements.** Le noyau annonce ce qui arrive ; les packs qui s'y intéressent
agissent. Le noyau ne sait jamais qui écoute, ni ce qui sera fait.

| Événement | Quand | Pourquoi un pack en a besoin |
|---|---|---|
| `panic(session)` | arrêt d'urgence | couper ce qu'il a en cours — aucun pack ne connaît les autres |
| `view_shown(session, view_id)` | une Vue s'affiche dans un Player | remettre son matériel dans le bon état sans attendre un événement fortuit (BUG-019, BUG-029) |
| `device_changed(session, device)` | Device créé ou modifié | réagir au sien (rouvrir une écoute sur un port changé) |
| `flow_changed(session, widget_id)` | un flux de blocs est enregistré | invalider un index qu'il tenait sur les blocs (les adresses OSC écoutées) |

**2. Trois registres**, pour ce qu'un événement ne couvre pas — il ne s'agit pas de réagir mais
d'être la réponse à une question que le noyau se pose :

- `device_kind` : quels `kind` de Device existent, et — pour ceux qui visent un port de la
  machine — quelle clé de config le porte et comment lister les ports disponibles. Sans ça,
  `kind` étant une chaîne libre depuis R3, une faute de frappe créerait un périphérique muet
  sans rien signaler, et l'import d'un projet ne pourrait pas dire « ce port n'existe pas ici ».
- `pl_api` : un helper exposé aux scripts de l'opérateur (`pl.dmx`, `pl.audio`…). Sans ça,
  passer le domaine en pack casserait tous les scripts déjà écrits.
- `led_sink` : qui sait allumer le retour physique d'un widget. Le pack qui CALCULE une couleur
  (DMX, depuis ses projecteurs) et celui qui sait l'AFFICHER (MIDI, sur un pad RGB) sont deux
  packs différents, et un pack n'importe jamais un autre pack. Le noyau est le passe-plat.
- `led_bulk_sink` : le même passe-plat, pour PLUSIEURS widgets d'un coup. Un pack qui anime des
  pads (un spectre sonore, par exemple) en repeint des dizaines par image ; un appel par widget
  produit un message matériel par widget, ce que les contrôleurs ne supportent pas (BUG-018,
  BUG-020, BUG-026, BUG-027). Le noyau ne sait toujours rien du matériel : il transmet une liste
  au lieu d'une couleur, et c'est le pack qui affiche qui décide comment la regrouper.
- `file_store` : où vivent les fichiers qu'un champ de bloc référence, pour que l'export d'un
  projet les emporte sans savoir qu'il s'agit de sons.
"""

import logging
from pathlib import Path
from typing import Any, Callable

_logger = logging.getLogger("padloom2.extensions")

# --- bus d'événements ---------------------------------------------------------------

_listeners: dict[str, list[Callable]] = {}


def on(event: str, listener: Callable, first: bool = False) -> None:
    """Abonne un pack à un événement du noyau.

    `first` : à jouer avant les autres abonnés. Deux cas le justifient — un séquenceur doit
    couper avant les autres (sinon il relance des blocs derrière eux), et une valeur de base
    doit être posée avant qu'un autre pack ne l'écrase (la couleur configurée d'un widget,
    puis sa couleur live).
    """
    listeners = _listeners.setdefault(event, [])
    listeners.insert(0, listener) if first else listeners.append(listener)


def listeners(event: str) -> list[Callable]:
    return list(_listeners.get(event, []))


def emit(event: str, *args) -> None:
    """Annonce un événement synchrone. Un abonné qui échoue est signalé mais n'empêche pas les
    autres d'agir : sur un rappel best-effort (matériel absent, port fermé), un pack muet ne
    doit pas priver les autres."""
    for listener in listeners(event):
        try:
            listener(*args)
        except Exception:
            _logger.warning("Écouteur de « %s » en échec", event, exc_info=True)


async def emit_async(event: str, *args) -> None:
    for listener in listeners(event):
        try:
            await listener(*args)
        except Exception:
            _logger.warning("Écouteur de « %s » en échec", event, exc_info=True)


# --- registres ----------------------------------------------------------------------

_device_kinds: dict[str, str] = {}
_device_ports: dict[str, tuple[str, Callable[[], list[str]]]] = {}
_pl_apis: dict[str, Callable[[Any], Any]] = {}
_led_sink: Callable[[Any, int, tuple[int, int, int]], None] | None = None
_led_bulk_sink: Callable[[Any, list[tuple[int, tuple[int, int, int]]]], None] | None = None
_file_stores: dict[str, Callable[[], Path]] = {}


def register_device_kind(
    kind: str,
    label: str,
    port_key: str | None = None,
    list_ports: Callable[[], list[str]] | None = None,
) -> None:
    """`port_key` / `list_ports` : pour un kind qui vise un port physique de la machine (un port
    MIDI, un port série). L'import d'un projet s'en sert pour détecter un port absent et
    proposer un remplaçant, sans connaître un seul protocole.

    `list_ports` est appelé au moment de s'en servir, jamais capturé : la liste des ports change
    quand on branche un appareil (et les tests la remplacent)."""
    _device_kinds[kind] = label
    if port_key is not None and list_ports is not None:
        _device_ports[kind] = (port_key, list_ports)


def device_kinds() -> dict[str, str]:
    return dict(_device_kinds)


def device_ports(kind: str) -> tuple[str, list[str]] | None:
    """(clé de config, ports disponibles ici) pour ce kind, ou None s'il ne vise pas un port —
    ou si les lister a échoué (matériel absent, permission refusée)."""
    entry = _device_ports.get(kind)
    if entry is None:
        return None
    key, lister = entry
    try:
        return key, lister()
    except Exception:
        return None


def register_pl_api(name: str, factory: Callable[[Any], Any]) -> None:
    _pl_apis[name] = factory


def pl_apis() -> dict[str, Callable[[Any], Any]]:
    return dict(_pl_apis)


def register_led_sink(sink: Callable[[Any, int, tuple[int, int, int]], None]) -> None:
    globals()["_led_sink"] = sink


def led_set(session: Any, widget_id: int, rgb: tuple[int, int, int]) -> None:
    """Pousse une couleur vers le retour physique d'un widget. Sans puits enregistré (pack
    retiré, aucun matériel), ne fait rien — calculer une couleur que personne n'affiche n'est
    pas une erreur."""
    if _led_sink is not None:
        try:
            _led_sink(session, widget_id, rgb)
        except Exception:
            _logger.warning("Retour physique en échec (widget=%s)", widget_id, exc_info=True)


def register_led_bulk_sink(sink: Callable[[Any, list[tuple[int, tuple[int, int, int]]]], None]) -> None:
    globals()["_led_bulk_sink"] = sink


def led_set_many(session: Any, entries: list[tuple[int, tuple[int, int, int]]]) -> None:
    """Pousse une couleur vers le retour physique de PLUSIEURS widgets en une fois.

    Même contrat que `led_set` — sans puits enregistré, ne fait rien —, mais le pack qui
    affiche reçoit toute la liste et peut la regrouper comme son matériel l'exige. À préférer
    dès qu'on repeint plus de quelques widgets à la fois : un appel par widget produit une
    rafale de messages qui fait décrocher un contrôleur réel."""
    if _led_bulk_sink is not None and entries:
        try:
            _led_bulk_sink(session, entries)
        except Exception:
            _logger.warning("Retour physique en masse en échec (%d widgets)", len(entries), exc_info=True)


def register_file_store(field_type: str, directory: Callable[[], Path]) -> None:
    """Déclare que les champs de ce type portent un chemin relatif à un dossier. L'export d'un
    projet y prend les fichiers à emporter, sans savoir ce qu'ils contiennent.

    Une fonction, pas un chemin : le dossier est un réglage du pack qui peut changer (et que
    les tests déplacent), donc il se lit au moment de s'en servir."""
    _file_stores[field_type] = directory


def file_stores() -> dict[str, Path]:
    return {field_type: resolve() for field_type, resolve in _file_stores.items()}
