def test_create_widget_requires_existing_view(client):
    resp = client.post("/api/widgets", json={"view_id": 999, "kind": "pad"})
    assert resp.status_code == 404


def test_create_and_list_widgets_scoped_to_view(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    other_view_id = client.post("/api/views", json={"name": "Live Set 2"}).json()["id"]

    client.post(
        "/api/widgets",
        json={"view_id": view_id, "kind": "pad", "layout": {"col": 0, "row": 0}},
    )
    client.post("/api/widgets", json={"view_id": other_view_id, "kind": "slider"})

    resp = client.get("/api/widgets", params={"view_id": view_id})
    assert resp.status_code == 200
    widgets = resp.json()
    assert len(widgets) == 1
    assert widgets[0]["kind"] == "pad"
    assert widgets[0]["layout"] == {"col": 0, "row": 0}


def test_update_and_delete_widget(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    widget_id = client.post(
        "/api/widgets", json={"view_id": view_id, "kind": "pad"}
    ).json()["id"]

    resp = client.patch(f"/api/widgets/{widget_id}", json={"style": {"color": "#7c6ff7"}})
    assert resp.status_code == 200
    assert resp.json()["style"] == {"color": "#7c6ff7"}

    resp = client.delete(f"/api/widgets/{widget_id}")
    assert resp.status_code == 204
    assert client.get(f"/api/widgets/{widget_id}").status_code == 404


def test_patch_ignores_unknown_fields(client):
    # `feedback_source` (mort depuis DEC-47) et `midi_binding` (remplacé par la table
    # `binding` en R3) ont disparu du modèle. Un client resté sur l'ancienne API ne doit
    # pas se prendre une erreur : les champs inconnus sont ignorés en silence.
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]

    resp = client.patch(
        f"/api/widgets/{widget_id}",
        json={"style": {"fixture_id": 9}, "feedback_source": {"fixture_id": 42}, "midi_binding": {}},
    )

    assert resp.status_code == 200
    assert resp.json()["style"] == {"fixture_id": 9}


def test_local_no_sequential_per_view_and_stable_after_deletion(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    other_view_id = client.post("/api/views", json={"name": "Live Set 2"}).json()["id"]

    w1 = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()
    w2 = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()
    other_w1 = client.post("/api/widgets", json={"view_id": other_view_id, "kind": "pad"}).json()

    assert (w1["local_no"], w2["local_no"]) == (1, 2)
    assert other_w1["local_no"] == 1  # numérotation propre à chaque vue

    client.delete(f"/api/widgets/{w1['id']}")
    w3 = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()
    assert w3["local_no"] == 3  # jamais réutilisé, même après suppression du 1er


def test_view_read_includes_its_widgets(client):
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"})
    client.post("/api/widgets", json={"view_id": view_id, "kind": "knob"})

    resp = client.get(f"/api/views/{view_id}")
    types = {w["kind"] for w in resp.json()["widgets"]}
    assert types == {"pad", "knob"}
