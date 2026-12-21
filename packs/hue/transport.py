"""Parler à un bridge Philips Hue (API v1 locale, HTTP simple) : appairage, découverte des
lampes, réglage d'une lampe. Pas de TLS, pas de CLIP v2 : la v1 suffit à un dimmer et reste la
plus simple à parler depuis un réseau local de confiance.
"""

import httpx


class HueLinkButtonError(Exception):
    """Le bouton du bridge n'a pas été pressé dans les 30 s qui précèdent l'appairage."""


async def pair(host: str) -> str:
    url = f"http://{host}/api"
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.post(url, json={"devicetype": "padloom2#hue"})
        response.raise_for_status()
        result = response.json()
    entry = result[0] if result else {}
    if "success" in entry:
        return entry["success"]["username"]
    raise HueLinkButtonError(entry.get("error", {}).get("description", "Bouton du bridge non pressé"))


async def list_lights(host: str, username: str) -> list[dict]:
    url = f"http://{host}/api/{username}/lights"
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        lights = response.json()
    return [
        {"id": light_id, "name": light.get("name", light_id)}
        for light_id, light in sorted(lights.items(), key=lambda kv: int(kv[0]))
    ]


async def set_state(host: str, username: str, light_id: str, state: dict) -> None:
    url = f"http://{host}/api/{username}/lights/{light_id}/state"
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.put(url, json=state)
        response.raise_for_status()
