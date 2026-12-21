"""Helper `pl.osc` exposé aux scripts. Déplacé depuis `blocks/pl.py` en R4."""

from sqlmodel import Session

from models import Device

from . import transport as osc


class OscApi:
    def __init__(self, session: Session) -> None:
        self._session = session

    def send(self, device_id: int, address: str, args: list | None = None) -> None:
        device = self._session.get(Device, device_id)
        if device is None or device.kind != "osc":
            raise ValueError(f"Device {device_id} introuvable ou n'est pas OSC")
        osc.send(device.config["host"], device.config["port"], address, args or [])
