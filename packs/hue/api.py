"""Helper `pl.hue` exposé aux scripts et aux blocs de ce pack."""

from sqlmodel import Session

from models import Device

from . import entities
from . import transport as hue


class HueApi:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _resolve(self, light_entity_id: int) -> tuple["entities.Light", Device]:
        light = entities.light(self._session, light_entity_id)
        if light is None:
            raise ValueError(f"Lampe {light_entity_id} introuvable")
        device = self._session.get(Device, light.device_id)
        if device is None or device.kind != "hue_bridge":
            raise ValueError(f"Device {light.device_id} introuvable ou n'est pas un bridge Hue")
        return light, device

    async def set_brightness(self, light_entity_id: int, bri: int) -> None:
        light, device = self._resolve(light_entity_id)
        await hue.set_state(device.config["host"], device.config["username"], light.light_id, {"bri": bri})

    async def set_power(self, light_entity_id: int, on: bool) -> None:
        light, device = self._resolve(light_entity_id)
        await hue.set_state(device.config["host"], device.config["username"], light.light_id, {"on": on})
