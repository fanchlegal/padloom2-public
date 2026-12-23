"""Pack séquences : une timeline de blocs positionnés dans le temps.

Une séquence est une `Entity` de kind « sequence », mais garde son routeur et son éditeur :
une timeline n'est pas un formulaire, la page générique d'entités ne saurait pas la rendre.
"""

# Aliasé : sans ça, le nom `entities` du noyau masquerait le sous-module `entities` de ce
# pack pour ses propres imports relatifs (collision classique paquet/module de même nom).
import entities as entity_registry
import extensions

from . import engine, entities as sequence_entities, router
from .api import SequenceApi


async def _panic(session) -> None:
    # En premier dans l'ordre d'enregistrement : sinon une séquence relancerait des blocs
    # pendant que les autres packs coupent.
    await engine.stop_all()


def setup(app) -> None:
    entity_registry.register("sequence", sequence_entities.list_sequences, label="Séquences", page="/p/sequences")
    extensions.on("panic", _panic, first=True)
    extensions.register_pl_api("sequence", SequenceApi)
    if app is not None:
        app.include_router(router.router)
