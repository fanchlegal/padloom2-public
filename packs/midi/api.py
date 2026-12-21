"""Helper `pl.midi` exposé aux scripts. Déplacé depuis `blocks/pl.py` en R4."""

from sqlmodel import Session

from models import Device

from . import transport as midi


class MidiApi:
    def __init__(self, session: Session) -> None:
        self._session = session

    def send(self, device_id: int, message_type: str, **kwargs: int) -> None:
        device = self._session.get(Device, device_id)
        if device is None or device.kind != "midi":
            raise ValueError(f"Device {device_id} introuvable ou n'est pas MIDI")
        message = midi.build_message(message_type, **kwargs)
        midi.send(device.config["port_name"], message)
