"""Pack Hue : un kind de Device « hue_bridge » (bridge Philips Hue, API v1 locale), les lampes
qu'on y déclare (`hue_light`), et deux blocs — luminosité et allumage/extinction séparés
(invariant 3 : deux comportements, deux briques).
"""

import entities as entity_registry
import extensions

from . import entities as hue_entities
from . import router
from .api import HueApi


def setup(app) -> None:
    extensions.register_device_kind("hue_bridge", "Bridge Hue")
    entity_registry.register(
        "hue_light",
        hue_entities.list_lights,
        hue_entities.validate_light,
        label="Lampes Hue",
        fields=hue_entities.LIGHT_FIELDS,
        editable=True,
        page="/p/hue-lights",
    )
    extensions.register_pl_api("hue", HueApi)
    if app is not None:
        app.include_router(router.router)
