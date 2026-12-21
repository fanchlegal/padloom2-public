from contextlib import contextmanager

import httpx
import pytest

from models import Device, Entity
from packs.hue import entities as hue_entities
from packs.hue import transport as hue
from packs.hue.transport import HueLinkButtonError


@contextmanager
def mock_bridge(handler):
    real_client = httpx.AsyncClient
    httpx.AsyncClient = lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    try:
        yield
    finally:
        httpx.AsyncClient = real_client


async def test_pair_returns_the_username_on_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://192.168.1.20/api"
        return httpx.Response(200, json=[{"success": {"username": "abc123"}}])

    with mock_bridge(handler):
        username = await hue.pair("192.168.1.20")

    assert username == "abc123"


async def test_pair_raises_when_the_link_button_was_not_pressed():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"error": {"type": 101, "description": "link button not pressed"}}])

    with mock_bridge(handler):
        with pytest.raises(HueLinkButtonError):
            await hue.pair("192.168.1.20")


async def test_list_lights_flattens_and_sorts_by_numeric_id():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://192.168.1.20/api/abc123/lights"
        return httpx.Response(
            200,
            json={"10": {"name": "Salon"}, "2": {"name": "Cuisine"}},
        )

    with mock_bridge(handler):
        result = await hue.list_lights("192.168.1.20", "abc123")

    assert result == [{"id": "2", "name": "Cuisine"}, {"id": "10", "name": "Salon"}]


async def test_set_state_puts_the_state_body():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "PUT"
        assert str(request.url) == "http://192.168.1.20/api/abc123/lights/2/state"
        assert request.content == b'{"bri":200}'
        return httpx.Response(200, json=[{"success": {"/lights/2/state/bri": 200}}])

    with mock_bridge(handler):
        await hue.set_state("192.168.1.20", "abc123", "2", {"bri": 200})


def test_validate_light_rejects_a_device_of_the_wrong_kind(db_session):
    device = Device(name="pas hue", kind="osc", config={})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    with pytest.raises(ValueError):
        hue_entities.validate_light(db_session, {"device_id": device.id, "light_id": "2"})


def test_validate_light_rejects_a_blank_light_id(db_session):
    device = Device(name="bridge", kind="hue_bridge", config={"host": "192.168.1.20", "username": "abc123"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    with pytest.raises(ValueError):
        hue_entities.validate_light(db_session, {"device_id": device.id, "light_id": " "})


async def test_hue_api_set_brightness_resolves_light_then_device(db_session):
    from packs.hue.api import HueApi

    device = Device(name="bridge", kind="hue_bridge", config={"host": "192.168.1.20", "username": "abc123"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    light = Entity(kind="hue_light", name="Salon", project_id=1, data={"device_id": device.id, "light_id": "2"})
    db_session.add(light)
    db_session.commit()
    db_session.refresh(light)

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://192.168.1.20/api/abc123/lights/2/state"
        assert request.content == b'{"bri":200}'
        return httpx.Response(200, json=[{"success": True}])

    with mock_bridge(handler):
        await HueApi(db_session).set_brightness(light.id, 200)


async def test_hue_api_set_power(db_session):
    from packs.hue.api import HueApi

    device = Device(name="bridge", kind="hue_bridge", config={"host": "192.168.1.20", "username": "abc123"})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    light = Entity(kind="hue_light", name="Salon", project_id=1, data={"device_id": device.id, "light_id": "2"})
    db_session.add(light)
    db_session.commit()
    db_session.refresh(light)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.content == b'{"on":false}'
        return httpx.Response(200, json=[{"success": True}])

    with mock_bridge(handler):
        await HueApi(db_session).set_power(light.id, False)


def test_list_bridge_lights_route_rejects_a_device_of_the_wrong_kind(client):
    device = client.post(
        "/api/devices", json={"name": "pas hue", "kind": "osc", "config": {}, "project_id": 1}
    ).json()

    response = client.get(f"/api/hue/devices/{device['id']}/lights")

    assert response.status_code == 400
