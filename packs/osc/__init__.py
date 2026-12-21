"""Pack OSC : un kind de Device « osc », un bloc de sortie, et l'écoute OSC en entrée."""

import extensions

from . import input as osc_input
from . import router
from .api import OscApi


def _on_flow_changed(session, widget_id: int) -> None:
    """L'écoute OSC tient un index adresse -> widget construit depuis les flux : un flux
    enregistré peut l'avoir invalidé."""
    osc_input.invalidate()


def setup(app) -> None:
    extensions.register_device_kind("osc", "Cible OSC")
    extensions.on("flow_changed", _on_flow_changed)
    extensions.register_pl_api("osc", OscApi)
    if app is not None:
        app.include_router(router.router)


async def start() -> None:
    await osc_input.start()


def stop() -> None:
    osc_input.stop()
