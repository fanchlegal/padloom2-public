def _make_widget(client) -> int:
    view_id = client.post("/api/views", json={"name": "Live Set 1"}).json()["id"]
    return client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]


def test_get_block_flow_creates_it_lazily(client):
    widget_id = _make_widget(client)

    resp = client.get(f"/api/widgets/{widget_id}/block-flow")
    assert resp.status_code == 200
    body = resp.json()
    assert body["widget_id"] == widget_id
    assert body["graph_data"] == {"nodes": [], "edges": []}


def test_get_block_flow_for_unknown_widget_returns_404(client):
    assert client.get("/api/widgets/999/block-flow").status_code == 404


def test_update_block_flow_persists_graph(client):
    widget_id = _make_widget(client)
    graph = {
        "nodes": [{"id": "t1", "type": "trigger"}, {"id": "s1", "type": "script", "data": {"code": "ctx['x']=1"}}],
        "edges": [{"id": "e1", "source": "t1", "target": "s1"}],
    }

    resp = client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})
    assert resp.status_code == 200
    assert resp.json()["graph_data"] == graph

    resp = client.get(f"/api/widgets/{widget_id}/block-flow")
    assert resp.json()["graph_data"] == graph


def test_trigger_executes_the_saved_flow(client):
    widget_id = _make_widget(client)
    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "s1", "type": "script", "data": {"code": "ctx['doubled'] = ctx['v'] * 2"}},
        ],
        "edges": [{"id": "e1", "source": "t1", "target": "s1"}],
    }
    client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})

    resp = client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {"v": 21}})
    assert resp.status_code == 200
    body = resp.json()
    assert body["context"]["doubled"] == 42
    assert body["steps"] == [{"node_id": "s1", "type": "script", "handle": "default", "error": None}]


def test_trigger_unknown_widget_returns_404(client):
    resp = client.post("/api/widgets/999/trigger", json={"context": {}})
    assert resp.status_code == 404


def test_trigger_sets_trigger_source_to_http(client):
    # INPUTS-01 : ctx["trigger_source"] distingue l'origine d'un déclenchement
    # (bloc route_by_trigger_source) — un appel HTTP (clic Player, API, panneau
    # "Tester") vaut toujours "http", jamais falsifiable depuis le corps envoyé.
    widget_id = _make_widget(client)

    resp = client.post(
        f"/api/widgets/{widget_id}/trigger", json={"context": {"trigger_source": "spoofed"}}
    )

    assert resp.json()["context"]["trigger_source"] == "http"


def test_trigger_broadcasts_widget_value_when_context_carries_one(client, monkeypatch):
    # Un fader bougé à l'écran : les autres écrans et l'enregistreur de séquence l'entendent,
    # comme un fader MIDI ou OSC. Un appui sans valeur ne diffuse que `widget_triggered`.
    import live

    sent: list[dict] = []

    async def capture(message: dict) -> None:
        sent.append(message)

    monkeypatch.setattr(live, "broadcast", capture)
    widget_id = _make_widget(client)

    client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {"v": 0.42}})
    client.post(f"/api/widgets/{widget_id}/trigger", json={"context": {}})

    assert sent == [
        {"type": "widget_triggered", "widget_id": widget_id},
        {"type": "widget_value", "widget_id": widget_id, "v": 0.42},
        {"type": "widget_triggered", "widget_id": widget_id},
    ]
