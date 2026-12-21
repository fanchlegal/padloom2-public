"""Déclencheurs externes d'un widget (table `binding`, R3).

Le point à protéger : un widget peut en porter PLUSIEURS, de kinds différents — c'est ce que
le champ unique `Widget.midi_binding` de la v1 rendait impossible.
"""


def _widget(client) -> int:
    view = client.post("/api/views", json={"name": "V", "project_id": 1}).json()
    return client.post("/api/widgets", json={"view_id": view["id"], "kind": "pad"}).json()["id"]


def test_a_widget_can_carry_several_bindings_of_different_kinds(client):
    widget_id = _widget(client)
    midi = {"device_id": 1, "message": "note", "note": 40, "channel": 0}
    osc = {"address": "/go"}

    assert client.post(
        "/api/bindings", json={"widget_id": widget_id, "kind": "midi", "config": midi}
    ).status_code == 201
    assert client.post(
        "/api/bindings", json={"widget_id": widget_id, "kind": "osc", "config": osc}
    ).status_code == 201

    bindings = client.get(f"/api/bindings?widget_id={widget_id}").json()
    assert {b["kind"]: b["config"] for b in bindings} == {"midi": midi, "osc": osc}
    # Lus avec le widget, pour éviter un aller-retour de plus à l'affichage d'une vue.
    assert len(client.get(f"/api/widgets/{widget_id}").json()["bindings"]) == 2


def test_bindings_can_be_filtered_by_kind(client):
    widget_id = _widget(client)
    client.post("/api/bindings", json={"widget_id": widget_id, "kind": "midi", "config": {}})
    client.post("/api/bindings", json={"widget_id": widget_id, "kind": "osc", "config": {}})

    assert len(client.get("/api/bindings?kind=osc").json()) == 1


def test_update_and_delete_a_binding(client):
    widget_id = _widget(client)
    binding = client.post(
        "/api/bindings", json={"widget_id": widget_id, "kind": "midi", "config": {"note": 1}}
    ).json()

    patched = client.patch(f"/api/bindings/{binding['id']}", json={"config": {"note": 2}})
    assert patched.status_code == 200 and patched.json()["config"] == {"note": 2}

    assert client.delete(f"/api/bindings/{binding['id']}").status_code == 204
    assert client.get(f"/api/bindings?widget_id={widget_id}").json() == []


def test_binding_on_a_missing_widget_is_refused(client):
    resp = client.post("/api/bindings", json={"widget_id": 999, "kind": "midi", "config": {}})
    assert resp.status_code == 404


def test_deleting_a_widget_takes_its_bindings_with_it(client):
    widget_id = _widget(client)
    client.post("/api/bindings", json={"widget_id": widget_id, "kind": "midi", "config": {}})

    client.delete(f"/api/widgets/{widget_id}")

    assert client.get(f"/api/bindings?widget_id={widget_id}").json() == []
