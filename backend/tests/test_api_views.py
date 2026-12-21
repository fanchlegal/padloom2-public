def test_create_and_get_view(client):
    resp = client.post("/api/views", json={"name": "Live Set 1"})
    assert resp.status_code == 201
    view_id = resp.json()["id"]

    resp = client.get(f"/api/views/{view_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Live Set 1"
    assert body["canvas_mode"] == "grid"
    assert body["canvas_config"] == {"cols": 8, "rows": 6, "cell_size": 100, "gap": 12}
    assert body["widgets"] == []


def test_get_unknown_view_returns_404(client):
    resp = client.get("/api/views/999")
    assert resp.status_code == 404


def test_list_views_returns_summaries(client):
    client.post("/api/views", json={"name": "Live Set 1"})
    client.post("/api/views", json={"name": "Live Set 2"})

    resp = client.get("/api/views?project_id=1")
    assert resp.status_code == 200
    names = {v["name"] for v in resp.json()}
    assert names == {"Live Set 1", "Live Set 2"}


def test_list_views_scoped_to_project(client):
    other_project_id = client.post("/api/projects", json={"name": "Autre spectacle"}).json()["id"]
    client.post("/api/views", json={"name": "Vue projet 1", "project_id": 1})
    client.post("/api/views", json={"name": "Vue autre projet", "project_id": other_project_id})

    resp = client.get("/api/views?project_id=1")
    names = {v["name"] for v in resp.json()}
    assert names == {"Vue projet 1"}

    resp = client.get(f"/api/views?project_id={other_project_id}")
    names = {v["name"] for v in resp.json()}
    assert names == {"Vue autre projet"}


def test_update_view_partial(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]

    resp = client.patch(f"/api/views/{view_id}", json={"canvas_mode": "free"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["canvas_mode"] == "free"
    assert body["name"] == "Live Set 1"


def test_delete_view_cascades_to_widgets(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"})

    resp = client.delete(f"/api/views/{view_id}")
    assert resp.status_code == 204

    resp = client.get("/api/widgets")
    assert resp.json() == []


def _make_fixture(client, project_id: int, name: str, base_channel: int) -> int:
    device_id = client.post(
        "/api/devices",
        json={"name": f"Univers {name}", "kind": "dmx_artnet", "config": {}, "project_id": project_id},
    ).json()["id"]
    return client.post(
        "/api/entities/fixture",
        json={
            "name": name,
            "project_id": project_id,
            "data": {"device_id": device_id, "base_channel": base_channel, "roles": {"red": 0}},
        },
    ).json()["id"]


def _make_midi_device(client, project_id: int, name: str) -> int:
    return client.post(
        "/api/devices",
        json={"name": name, "kind": "midi", "config": {"port_name": name}, "project_id": project_id},
    ).json()["id"]


def test_duplicate_view_same_project_keeps_fixture_and_remaps_midi_binding(client):
    # DEC-31 : midi_binding.device_id est désormais remappé par nom de Device
    # (kind=midi) comme les autres références — ici même projet, donc même nom
    # trouvé, donc le binding survit à la copie (note/canal inchangés).
    fixture_id = _make_fixture(client, 1, "Proj 1", 1)
    device_id = _make_midi_device(client, 1, "Contrôleur")
    view_id = client.post("/api/views", json={"name": "Source", "project_id": 1}).json()["id"]
    widget_id = client.post(
        "/api/widgets",
        json={
            "view_id": view_id,
            "kind": "pad",
            "style": {"fixture_id": fixture_id},
        },
    ).json()["id"]
    client.post(
        "/api/bindings",
        json={
            "widget_id": widget_id,
            "kind": "midi",
            "config": {"device_id": device_id, "message": "note", "note": 10, "channel": 0},
        },
    )
    client.put(
        f"/api/widgets/{widget_id}/block-flow",
        json={
            "graph_data": {
                "nodes": [
                    {"id": "n1", "type": "trigger", "position": {"x": 0, "y": 0}, "data": {}},
                    {
                        "id": "n2",
                        "type": "select_fixture",
                        "position": {"x": 0, "y": 0},
                        "data": {"fixture_ids": [fixture_id], "mode": "toggle"},
                    },
                ],
                "edges": [],
            }
        },
    )

    resp = client.post(f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": 1})
    assert resp.status_code == 201
    body = resp.json()
    assert body["warnings"] == []
    copy_view = body["view"]
    assert copy_view["is_template"] is False

    copy_widget = copy_view["widgets"][0]
    assert copy_widget["style"]["fixture_id"] == fixture_id
    assert copy_widget["bindings"][0]["config"] == {
        "device_id": device_id,
        "message": "note",
        "note": 10,
        "channel": 0,
    }

    copy_flow = client.get(f"/api/widgets/{copy_widget['id']}/block-flow").json()
    select_node = next(n for n in copy_flow["graph_data"]["nodes"] if n["type"] == "select_fixture")
    assert select_node["data"]["fixture_ids"] == [fixture_id]


def test_duplicate_view_cross_project_remaps_midi_binding_by_device_name(client):
    source_device_id = _make_midi_device(client, 1, "APC mini mk2")
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    target_device_id = _make_midi_device(client, other_project_id, "APC mini mk2")
    assert target_device_id != source_device_id

    view_id = client.post(
        "/api/views", json={"name": "Modèle", "is_template": True}
    ).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    client.post(
        "/api/bindings",
        json={"widget_id": widget_id, "kind": "midi", "config": {"device_id": source_device_id, "message": "note", "note": 42, "channel": 0}},
    )

    resp = client.post(
        f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": other_project_id}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["warnings"] == []

    copy_widget = body["view"]["widgets"][0]
    assert copy_widget["bindings"][0]["config"]["device_id"] == target_device_id
    assert copy_widget["bindings"][0]["config"]["note"] == 42


def test_duplicate_view_warns_when_no_matching_midi_device_in_target_project(client):
    source_device_id = _make_midi_device(client, 1, "Device Sans Équivalent")
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]

    view_id = client.post(
        "/api/views", json={"name": "Modèle", "is_template": True}
    ).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    client.post(
        "/api/bindings",
        json={"widget_id": widget_id, "kind": "midi", "config": {"device_id": source_device_id, "message": "note", "note": 1, "channel": 0}},
    )

    resp = client.post(
        f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": other_project_id}
    )
    body = resp.json()
    assert any("Device Sans Équivalent" in w for w in body["warnings"])

    copy_widget = body["view"]["widgets"][0]
    # Le déclencheur est recopié avec son device vidé (et un avertissement) : l'opérateur
    # n'a qu'à ré-apprendre le geste plutôt qu'à tout reconfigurer.
    assert copy_widget["bindings"][0]["config"]["device_id"] is None
    assert copy_widget["bindings"][0]["config"]["note"] == 1  # note/canal conservés, seul device_id est vidé


def test_duplicate_view_cross_project_remaps_by_name(client):
    source_fixture_id = _make_fixture(client, 1, "Proj 1", 1)
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    target_fixture_id = _make_fixture(client, other_project_id, "Proj 1", 50)
    assert target_fixture_id != source_fixture_id

    view_id = client.post("/api/views", json={"name": "Modèle", "project_id": 1}).json()["id"]
    widget_id = client.post(
        "/api/widgets", json={"view_id": view_id, "kind": "pad", "style": {"fixture_id": source_fixture_id}}
    ).json()["id"]
    client.put(
        f"/api/widgets/{widget_id}/block-flow",
        json={
            "graph_data": {
                "nodes": [
                    {
                        "id": "n1",
                        "type": "select_fixture",
                        "position": {"x": 0, "y": 0},
                        "data": {"fixture_ids": [source_fixture_id], "mode": "toggle"},
                    }
                ],
                "edges": [],
            }
        },
    )

    resp = client.post(
        f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": other_project_id}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["warnings"] == []

    copy_widget = body["view"]["widgets"][0]
    assert copy_widget["style"]["fixture_id"] == target_fixture_id

    copy_flow = client.get(f"/api/widgets/{copy_widget['id']}/block-flow").json()
    select_node = copy_flow["graph_data"]["nodes"][0]
    assert select_node["data"]["fixture_ids"] == [target_fixture_id]


def test_duplicate_view_cross_project_remaps_play_sequence_by_name(client):
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    source_id = client.post("/api/sequences", json={"name": "Acte 1", "project_id": 1}).json()["id"]
    target_id = client.post("/api/sequences", json={"name": "Acte 1", "project_id": other_project_id}).json()["id"]

    view_id = client.post("/api/views", json={"name": "Modèle", "project_id": 1}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    client.put(
        f"/api/widgets/{widget_id}/block-flow",
        json={
            "graph_data": {
                "nodes": [{"id": "n1", "type": "play_sequence", "position": {"x": 0, "y": 0}, "data": {"sequence_id": source_id}}],
                "edges": [],
            }
        },
    )

    body = client.post(f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": other_project_id}).json()

    assert body["warnings"] == []
    flow = client.get(f"/api/widgets/{body['view']['widgets'][0]['id']}/block-flow").json()
    assert flow["graph_data"]["nodes"][0]["data"]["sequence_id"] == target_id


def test_duplicate_view_warns_when_no_matching_name_in_target_project(client):
    source_fixture_id = _make_fixture(client, 1, "Proj Sans Équivalent", 1)
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]

    view_id = client.post("/api/views", json={"name": "Modèle", "project_id": 1}).json()["id"]
    widget_id = client.post(
        "/api/widgets", json={"view_id": view_id, "kind": "pad", "style": {"fixture_id": source_fixture_id}}
    ).json()["id"]
    client.put(
        f"/api/widgets/{widget_id}/block-flow",
        json={
            "graph_data": {
                "nodes": [
                    {
                        "id": "n1",
                        "type": "select_fixture",
                        "position": {"x": 0, "y": 0},
                        "data": {"fixture_ids": [source_fixture_id], "mode": "toggle"},
                    }
                ],
                "edges": [],
            }
        },
    )

    resp = client.post(
        f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": other_project_id}
    )
    body = resp.json()
    assert any("Proj Sans Équivalent" in w for w in body["warnings"])

    copy_widget = body["view"]["widgets"][0]
    assert copy_widget["style"]["fixture_id"] is None

    copy_flow = client.get(f"/api/widgets/{copy_widget['id']}/block-flow").json()
    assert copy_flow["graph_data"]["nodes"][0]["data"]["fixture_ids"] == []


def test_duplicate_view_of_a_template_produces_a_non_template_view(client):
    view_id = client.post(
        "/api/views", json={"name": "Modèle", "is_template": True}
    ).json()["id"]

    resp = client.post(f"/api/views/{view_id}/duplicate", json={"name": "Copie", "project_id": 1})
    assert resp.status_code == 201
    assert resp.json()["view"]["is_template"] is False
    assert resp.json()["view"]["project_id"] == 1
