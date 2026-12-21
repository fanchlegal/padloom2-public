from sqlmodel import Session, select

from errors import NotFoundError
from models import Device
from schemas.device import DeviceCreate, DeviceUpdate


def list_devices(session: Session, project_id: int) -> list[Device]:
    return list(session.exec(select(Device).where(Device.project_id == project_id)).all())


def get_device(session: Session, device_id: int) -> Device:
    device = session.get(Device, device_id)
    if device is None:
        raise NotFoundError("Device", device_id)
    return device


def create_device(session: Session, data: DeviceCreate) -> Device:
    device = Device(**data.model_dump())
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def update_device(session: Session, device_id: int, data: DeviceUpdate) -> Device:
    device = get_device(session, device_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(device, field, value)
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def delete_device(session: Session, device_id: int) -> None:
    device = get_device(session, device_id)
    session.delete(device)
    session.commit()
