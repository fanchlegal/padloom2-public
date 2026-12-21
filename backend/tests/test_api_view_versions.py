def _view_with_widget(client):
    view = client.post("/api/views", json={"name": "Vue", "project_id": 1}).json()
    widget = client.post(
        "/api/widgets", json={"view_id": view["id"], "kind": "pad", "layout": {"col": 1, "row": 1}}
    ).json()
    graph = {"nodes": [{"id": "t1", "type": "trigger"}], "edges": []}
    client.put(f"/api/widgets/{widget['id']}/block-flow", json={"graph_data": graph})
    return view, widget, graph


def test_widget_create_can_restore_local_no_and_its_binding(client):
    view, widget, _ = _view_with_widget(client)
    config = {"device_id": 1, "message": "note", "note": 40, "channel": 0}
    client.delete(f"/api/widgets/{widget['id']}")

    again = client.post(
        "/api/widgets",
        json={"view_id": view["id"], "kind": "pad", "local_no": widget["local_no"]},
    ).json()
    # Depuis R3 le déclencheur se recrée à part : la table `binding` est indépendante, ce qui
    # permet d'en avoir plusieurs par widget.
    client.post("/api/bindings", json={"widget_id": again["id"], "kind": "midi", "config": config})
    taken = client.post(
        "/api/widgets", json={"view_id": view["id"], "kind": "pad", "local_no": again["local_no"]}
    ).json()

    assert again["local_no"] == widget["local_no"]
    assert client.get(f"/api/widgets/{again['id']}").json()["bindings"][0]["config"] == config
    assert taken["local_no"] != again["local_no"]  # numéro déjà pris : on en attribue un nouveau


def test_restore_version_brings_back_deleted_widget_and_undoes_changes(client):
    view, widget, graph = _view_with_widget(client)
    other = client.post("/api/widgets", json={"view_id": view["id"], "kind": "slider"}).json()
    version = client.post(f"/api/views/{view['id']}/versions", json={"name": "avant"}).json()
    assert version["widget_count"] == 2

    client.patch(f"/api/widgets/{widget['id']}", json={"layout": {"col": 9, "row": 9}})
    client.delete(f"/api/widgets/{other['id']}")
    client.post("/api/widgets", json={"view_id": view["id"], "kind": "knob"})
    client.patch(f"/api/views/{view['id']}", json={"canvas_config": {"cols": 3}})

    restored = client.post(f"/api/views/{view['id']}/versions/{version['id']}/restore").json()

    by_no = {w["local_no"]: w for w in restored["widgets"]}
    assert sorted(by_no) == sorted([widget["local_no"], other["local_no"]])  # le knob ajouté a disparu
    assert "knob" not in [w["kind"] for w in restored["widgets"]]
    assert by_no[widget["local_no"]]["id"] == widget["id"]  # id conservé quand le widget existe encore
    assert by_no[widget["local_no"]]["layout"] == {"col": 1, "row": 1}
    assert by_no[other["local_no"]]["kind"] == "slider"  # supprimé puis recréé
    assert restored["canvas_config"] != {"cols": 3}
    assert client.get(f"/api/widgets/{widget['id']}/block-flow").json()["graph_data"] == graph


def test_restore_keeps_previous_state_as_a_new_version_and_versions_are_listed_newest_first(client):
    view, widget, _ = _view_with_widget(client)
    version = client.post(f"/api/views/{view['id']}/versions", json={"name": "v1"}).json()
    client.patch(f"/api/widgets/{widget['id']}", json={"layout": {"col": 5, "row": 5}})

    client.post(f"/api/views/{view['id']}/versions/{version['id']}/restore")
    names = [v["name"] for v in client.get(f"/api/views/{view['id']}/versions").json()]

    assert names == ["Avant restauration de « v1 »", "v1"]
    auto = client.get(f"/api/views/{view['id']}/versions").json()[0]
    back = client.post(f"/api/views/{view['id']}/versions/{auto['id']}/restore").json()
    assert back["widgets"][0]["layout"] == {"col": 5, "row": 5}  # on peut annuler la restauration


def test_versions_errors_and_cascade_with_view(client):
    view, _, _ = _view_with_widget(client)
    assert client.post(f"/api/views/{view['id']}/versions", json={"name": ""}).status_code == 422
    assert client.post(f"/api/views/{view['id']}/versions/999/restore").status_code == 404
    version = client.post(f"/api/views/{view['id']}/versions", json={"name": "x"}).json()
    other = client.post("/api/views", json={"name": "Autre", "project_id": 1}).json()
    assert client.delete(f"/api/views/{other['id']}/versions/{version['id']}").status_code == 404

    assert client.delete(f"/api/views/{view['id']}/versions/{version['id']}").status_code == 204
    client.post(f"/api/views/{view['id']}/versions", json={"name": "y"})
    assert client.delete(f"/api/views/{view['id']}").status_code == 204  # les versions partent avec la vue
