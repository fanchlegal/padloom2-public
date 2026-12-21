def test_create_and_get_project(client):
    resp = client.post("/api/projects", json={"name": "Spectacle B"})
    assert resp.status_code == 201
    project_id = resp.json()["id"]

    resp = client.get(f"/api/projects/{project_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Spectacle B"


def test_get_unknown_project_returns_404(client):
    resp = client.get("/api/projects/999")
    assert resp.status_code == 404


def test_list_projects_includes_default(client):
    resp = client.get("/api/projects")
    names = {p["name"] for p in resp.json()}
    assert "Défaut" in names


def test_update_project(client):
    project_id = client.post("/api/projects", json={"name": "Brouillon"}).json()["id"]

    resp = client.patch(f"/api/projects/{project_id}", json={"name": "Spectacle final"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Spectacle final"


def test_delete_project_cascades_to_views_devices_and_entities(client):
    project_id = client.post("/api/projects", json={"name": "À supprimer"}).json()["id"]
    view_id = client.post(
        "/api/views", json={"name": "Vue", "project_id": project_id}
    ).json()["id"]
    device_id = client.post(
        "/api/devices",
        json={"name": "Univers", "kind": "dmx_artnet", "config": {}, "project_id": project_id},
    ).json()["id"]
    client.post(
        "/api/entities/fixture",
        json={
            "name": "Proj",
            "project_id": project_id,
            "data": {"device_id": device_id, "base_channel": 1},
        },
    )
    client.post(
        "/api/entities/scene", json={"name": "Scene", "data": {"entries": []}, "project_id": project_id}
    )

    resp = client.delete(f"/api/projects/{project_id}")
    assert resp.status_code == 204

    assert client.get(f"/api/views/{view_id}").status_code == 404
    assert client.get(f"/api/devices/{device_id}").status_code == 404
    assert client.get(f"/api/entities/fixture?project_id={project_id}").json() == []
    assert client.get(f"/api/entities/scene?project_id={project_id}").json() == []
