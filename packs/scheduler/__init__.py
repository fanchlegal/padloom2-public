"""Pack planificateur : un flow se déclenche « toutes les X secondes » ou « à HH:MM tels jours »."""

import extensions

from . import loop


def _on_flow_changed(session, widget_id: int) -> None:
    loop.invalidate()


def setup(app) -> None:
    extensions.on("flow_changed", _on_flow_changed)


async def start() -> None:
    loop.start()


def stop() -> None:
    loop.stop()
