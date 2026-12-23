"""Les adresses qui se marchent dessus : un seul calcul, lu par la page, la fiche et la vérification."""

from packs.dmx.entities import Fixture
from packs.dmx.patch import alerts

RGB = {"red": 0, "green": 1, "blue": 2}


def fx(id: int, base: int, roles: dict | None = None, device: int = 1) -> Fixture:
    return Fixture(id, f"P{id}", 1, device, base, RGB if roles is None else roles)


def test_a_partial_overlap_names_both_and_the_channels():
    [found] = alerts([fx(2, 3), fx(1, 1)])
    assert found.a_corriger and found.projecteurs == [1, 2]
    assert found.texte == "« P1 » (canaux 1 à 3) et « P2 » (canaux 3 à 5) se partagent le canal 3"


def test_side_by_side_or_on_two_devices_is_fine():
    assert alerts([fx(1, 1), fx(2, 4), fx(3, 1, device=2)]) == []


def test_same_address_and_roles_is_a_group_not_a_mistake():
    [found] = alerts([fx(1, 1), fx(2, 1), fx(3, 1, dict(reversed(RGB.items())))])
    assert not found.a_corriger and found.projecteurs == [1, 2, 3]
    assert found.texte.startswith("« P1 », « P2 » et « P3 » ont la même adresse et les mêmes rôles (canaux 1 à 3)")


def test_same_address_but_other_roles_is_a_mistake():
    [found] = alerts([fx(1, 1), fx(2, 1, {"mode": 0, "red": 1})])
    assert found.a_corriger and "se partagent les canaux 1 à 2" in found.texte


def test_a_group_crossed_by_another_fixture_is_said_once():
    conflict, group = alerts([fx(1, 1), fx(2, 1), fx(3, 2)])
    assert conflict.a_corriger and conflict.projecteurs == [1, 2, 3]
    assert not group.a_corriger and group.projecteurs == [1, 2]


def test_channels_without_a_role_are_taken_too():
    [found] = alerts([fx(1, 10, {"red": 0, "dimmer": 6}), fx(2, 12, {"dimmer": 0})])
    assert found.a_corriger and found.texte.endswith("se partagent le canal 12")


def test_past_512():
    assert alerts([fx(1, 510)]) == []
    [found] = alerts([fx(1, 511)])
    assert found.a_corriger and "« P1 » va jusqu'au canal 513" in found.texte
    # Se croiser là où rien ne sort n'ajoute rien.
    assert ["jusqu'au" in a.texte for a in alerts([fx(1, 511), fx(2, 513, {})])] == [True, True]


def test_the_page_and_the_check_say_the_same_for_the_open_project(client):
    client.post("/api/projects", json={"name": "Autre"})
    device = client.post(
        "/api/devices", json={"name": "U", "kind": "dmx_artnet", "config": {"host": "127.0.0.1"}, "project_id": 1}
    ).json()["id"]

    def add(name: str, base: int, project_id: int = 1) -> int:
        data = {"device_id": device, "base_channel": base, "roles": RGB}
        body = {"name": name, "project_id": project_id, "data": data}
        return client.post("/api/entities/fixture", json=body).json()["id"]

    add("A", 1), add("A bis", 1), add("Ailleurs", 2, project_id=2)
    moved = add("B", 3)

    def seen() -> tuple[list, list, list]:
        page = client.get("/api/dmx/patch-alerts", params={"project_id": 1}).json()
        report = client.get("/api/verification/1").json()
        return page, [p for p in report["problemes"] if p["lien"] == "/p/fixtures"], report["verifies"]

    page, problems, oks = seen()
    assert [a["a_corriger"] for a in page] == [True, False]
    assert problems == [{"texte": page[0]["texte"], "lieu": "Projecteurs", "lien": "/p/fixtures"}]
    assert page[1]["texte"] in oks and "Ailleurs" not in str(page)

    client.patch(f"/api/entities/fixture/{moved}", json={"data": {"device_id": device, "base_channel": 4, "roles": RGB}})
    page, problems, _ = seen()
    assert [a["a_corriger"] for a in page] == [False] and problems == []
