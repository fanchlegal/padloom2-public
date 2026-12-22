"""Pack Simulateur lumière : une page 3D (`/p/simu`) qui montre le spectacle du projet courant.

Le moteur est dans `engine/` (TypeScript, sans Svelte), le schéma du document dans `schema.py`,
le rangement (des Entity du projet, emportées par son export) dans `store.py`, le direct (écoute
Art-Net et OSC en boucle locale) dans `live.py`. N'importe aucun
autre pack (DEC-130).
"""

from functools import partial

import entities as entity_registry

from . import live, router, schema, store


def _validate_show(_session, data: dict) -> dict:
    return schema.load(data).model_dump(exclude_none=True)


def setup(app) -> None:
    for kind, label in ((store.SHOW, "Spectacle du simulateur"), (store.VERSION, "Versions du simulateur"), (store.RENDER, "Images du simulateur"), (store.MODEL, "Objets 3D du simulateur")):
        validator = _validate_show if kind == store.SHOW else None
        entity_registry.register(kind, partial(store.list_names, kind=kind), validator, label=label)
    # Les salles : une bibliothèque commune à tous les projets, lue et écrite par les routes
    # génériques des entités (SIMU-07).
    entity_registry.register(
        store.ROOM, store.list_rooms, lambda _s, d: schema.load_room(d), label="Salles du simulateur", scoped=False
    )
    if app is not None:
        app.include_router(router.router)
        app.include_router(router.live_router)



async def start() -> None:
    await live.start()


def stop() -> None:
    live.stop()
