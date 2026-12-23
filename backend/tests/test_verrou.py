"""Le verrou de spectacle : ce qui modifie est refusé, ce qui joue passe."""

import pytest

from packs.verrou import guard


@pytest.fixture(autouse=True)
def _unlocked():
    guard._locked = False
    yield
    guard._locked = False


def _pad(client) -> tuple[int, int]:
    view = client.post("/api/views", json={"name": "Régie", "project_id": 1}).json()
    pad = {"view_id": view["id"], "kind": "pad", "layout": {"col": 0, "row": 0}, "style": {"label": "Go"}}
    return view["id"], client.post("/api/widgets", json=pad).json()["id"]


def _lock(client, on: bool) -> None:
    assert client.put("/api/verrou", json={"verrouille": on}).json() == {"verrouille": on}


def test_locked_refuses_every_change_and_still_plays(client):
    view, pad = _pad(client)
    _lock(client, True)
    for refused in (
        client.patch(f"/api/views/{view}", json={"name": "Autre"}),
        client.delete(f"/api/widgets/{pad}"),
        client.put(f"/api/widgets/{pad}/block-flow", json={"graph_data": {"nodes": [], "edges": []}}),
        client.post("/api/projects", json={"name": "Autre"}),
        client.post("/api/projects/import", files={"file": ("p.zip", b"", "application/zip")}),
        client.post("/api/macros/1/run"),
    ):
        assert refused.status_code == 423 and "verrouillé" in refused.json()["detail"]
    assert client.get(f"/api/views/{view}").json()["name"] == "Régie"
    assert client.post(f"/api/widgets/{pad}/trigger", json={}).status_code == 200
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "hello", "view_id": view})

    _lock(client, False)
    assert client.patch(f"/api/views/{view}", json={"name": "Autre"}).status_code == 200


def test_a_widget_in_the_player_may_use_its_own_routes():
    route = "/api/xxx/reglages/3"
    assert guard.allows("POST", route, "http://regie.local:8080/player/4")
    assert not guard.allows("POST", route, "http://regie.local:8080/views/4")
    assert not guard.allows("POST", route, "http://regie.local:8080/views/4?de=/player/4")
    assert not guard.allows("POST", route, "")


def test_playing_passes_from_anywhere_but_a_name_that_looks_like_it_does_not():
    assert guard.allows("POST", "/api/sequences/3/stop", "http://x/p/sequences/3")
    assert not guard.allows("POST", "/api/sequences", "http://x/p/sequences")
    assert not guard.allows("DELETE", "/api/block-library/stop", "http://x/blocks-library")  # un bloc nommé « stop »


def test_the_lock_survives_a_restart(monkeypatch, tmp_path):
    marker = tmp_path / "spectacle-verrouille"
    monkeypatch.setattr(guard, "_marker", lambda: marker)
    guard.set_locked(True)
    guard._locked = False
    guard.load()
    assert guard.is_locked()
    guard.set_locked(False)
    guard.load()
    assert not guard.is_locked() and not marker.exists()


def test_a_folder_that_cannot_be_written_locks_anyway_and_says_so(client, monkeypatch, tmp_path):
    monkeypatch.setattr(guard, "_marker", lambda: tmp_path / "absent" / "spectacle-verrouille")
    answer = client.put("/api/verrou", json={"verrouille": True})
    assert answer.status_code == 507 and "redémarrage" in answer.json()["detail"]
    assert client.get("/api/verrou").json() == {"verrouille": True}
