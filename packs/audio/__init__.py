"""Pack audio : lecture de fichiers sonores par groupe, avec fondus, boucles et retour de
progression vers les widgets."""

# Aliasé : sans ça, le nom `entities` du noyau masquerait le sous-module `entities` de ce
# pack pour ses propres imports relatifs (collision classique paquet/module de même nom).
import entities as entity_registry
import extensions

from . import channels, engine, files, router
from .api import AudioApi


def _audio_channels(session, project_id):
    # Type d'entité « virtuel » : pas une table, mais les groupes déjà utilisés dans les flows.
    # L'id EST le nom, d'où un champ `ref` qui stocke une chaîne et se déclare `creatable`.
    return [{"id": name, "name": name} for name in channels.list_channels(session)]


async def _panic(session) -> None:
    engine.stop_all()


def _sequence_channel_paused(channel: str) -> None:
    """Une séquence se met en pause (`extensions.emit`, `packs/sequences/engine.py`) : elle
    connaît ses propres canaux, pas les nôtres — c'est elle qui nous dit lequel figer plutôt
    que nous appeler en direct (§3.2)."""
    engine.pause(channel)


def _sequence_channel_resumed(channel: str) -> None:
    engine.resume(channel)


def setup(app) -> None:
    entity_registry.register("audio_channel", _audio_channels, label="Groupes audio")
    # Les champs `audio_file_select` portent un chemin relatif à la bibliothèque de sons :
    # l'export d'un projet les emporte sans savoir qu'il s'agit d'audio.
    extensions.register_file_store("files", lambda: files.AUDIO_FILES_DIR)
    extensions.on("panic", _panic)
    extensions.on("sequence_channel_paused", _sequence_channel_paused)
    extensions.on("sequence_channel_resumed", _sequence_channel_resumed)
    extensions.register_pl_api("audio", lambda session: AudioApi())
    if app is not None:
        app.include_router(router.router)
