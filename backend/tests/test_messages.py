"""Pack `signaux`, widget *Messages* : qui a envoyé, qui a vu, et un message ancien qui se sait ancien."""

import time

import pytest

from packs.signaux import messages, signals
from packs.verrou import guard


@pytest.fixture(autouse=True)
def _empty(monkeypatch):
    monkeypatch.setattr(messages, "_sent", {})
    monkeypatch.setattr(messages, "_screens", set())
    guard._locked = False
    yield
    guard._locked = False


@pytest.fixture
def view(client) -> int:
    """Une vue dont les postes « Régie » et « Plateau » existent."""
    return _view(client, "Régie", "Plateau")


def _view(client, *names: str, project: int = 1) -> int:
    view = client.post("/api/views", json={"name": "Vue", "project_id": project}).json()["id"]
    for name in names:
        client.post("/api/widgets", json={"view_id": view, "kind": "messages", "style": {"label": name}})
    return view


def _screen(client, view: int, name: str):
    return client.websocket_connect(f"/ws/signaux/messages?vue={view}&poste={name}")


def _send(ws, message: str, geste: str, late: float = 0.0) -> None:
    ws.send_json({"message": message, "geste": geste, "t": time.monotonic() - late})


def _report(ws, affiche=(), vu=(), visible: bool = True) -> None:
    ws.send_json({"visible": visible, "affiche": list(affiche), "vu": list(vu)})


def _until(ws, right) -> dict:
    for _ in range(12):
        state = ws.receive_json()
        if right(state):
            return state
    raise AssertionError(f"jamais reçu, dernier : {state}")


def _mine(geste: str, **expected):
    return lambda s: s["moi"] and s["moi"]["geste"] == geste and all(s["moi"][k] == v for k, v in expected.items())


def _theirs(*gestes: str):
    return lambda s: [m["geste"] for m in s["autres"]] == list(gestes)


def test_both_ways_with_the_show_locked(client, view):
    assert client.put("/api/verrou", json={"verrouille": True}).status_code == 200
    with _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as stage:
        assert booth.receive_json()["presents"] == []  # relié, mais il n'a encore rien dit
        _report(stage)
        _report(booth)
        _until(booth, lambda s: s["presents"] == ["Plateau"])

        _send(booth, "attends", "g1")
        [got] = _until(stage, _theirs("g1"))["autres"]
        assert (got["de"], got["message"], got["vu"]) == ("Régie", "attends", False) and got["depuis"] < 1
        assert _until(booth, _mine("g1"))["moi"]["affiche"] == []
        _report(stage, ["g1"])
        _until(booth, _mine("g1", affiche=["Plateau"], vus=[]))  # affiché n'est pas vu
        _report(stage, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Plateau"]))
        assert _until(stage, lambda s: s["autres"][0]["vu"])

        _send(stage, "probleme", "p1")
        assert _until(booth, _theirs("p1"))["autres"][0]["de"] == "Plateau"


def test_a_new_message_replaces_the_last_one_and_must_be_seen_again(client, view):
    with _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as stage:
        _send(booth, "attends", "g1")
        _until(stage, _theirs("g1"))
        _report(stage, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Plateau"]))
        _send(booth, "attends", "g2")
        assert _until(stage, _theirs("g2"))["autres"][0]["vu"] is False
        _report(stage, ["g1"], ["g1"])  # le doigt a touché juste avant le second envoi
        _until(booth, _mine("g2", vus=[]))
        _send(booth, "", "g3")
        assert _until(stage, _theirs())["autres"] == []


def test_a_message_stuck_in_the_network_never_arrives(client, view):
    with _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as stage:
        _send(booth, "pret", "vieux", late=signals.LATE + 1)
        booth.send_text("n'importe quoi")
        booth.send_json({"message": "danse", "geste": "x", "t": time.monotonic()})
        _send(booth, "attends", "g1")
        _until(stage, _theirs("g1"))
        _send(booth, "pret", "vieux", late=signals.LATE + 1)
        assert [stage.receive_json()["autres"][0]["geste"] for _ in range(2)] == ["g1", "g1"]


def test_a_screen_back_after_a_cut_gets_the_message_and_its_age(client, view):
    with _screen(client, view, "Régie") as booth:
        with _screen(client, view, "Plateau") as stage:
            _report(stage)
            _until(booth, lambda s: s["presents"])
        _until(booth, lambda s: not s["presents"])
        _send(booth, "probleme", "g1")
        _until(booth, _mine("g1", affiche=[], vus=[]))
        messages._sent[signals.post(1, "Régie")].at -= 90
        with _screen(client, view, "Plateau") as stage:
            [got] = _until(stage, _theirs("g1"))["autres"]
            assert got["depuis"] >= 90 and got["vu"] is False
            _report(stage, ["g1"], ["g1"])
            _until(booth, _mine("g1", vus=["Plateau"]))
        # Parti après l'avoir touché : c'est toujours vu, et on lit qu'il n'est plus là.
        assert _until(booth, lambda s: not s["presents"])["moi"]["vus"] == ["Plateau"]


def test_a_hidden_or_silent_screen_is_not_there(client, view):
    with _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as stage:
        _send(booth, "pret", "g1")
        _report(stage, ["g1"])
        _until(booth, _mine("g1", affiche=["Plateau"]))
        _report(stage, ["g1"], visible=False)
        assert _until(booth, lambda s: not s["presents"])["moi"]["affiche"] == []
        _report(stage, ["g1"])
        _until(booth, lambda s: s["presents"])
        for screen in messages._screens:
            screen.heard -= signals.SILENCE  # wifi perdu : la liaison reste ouverte, plus rien n'arrive
        _until(booth, lambda s: not s["presents"])


def test_two_screens_of_one_post_are_one_post(client, view):
    twin_view = _view(client, " plateau ")
    with (
        _screen(client, view, "Régie") as booth,
        _screen(client, view, "Plateau") as stage,
        _screen(client, twin_view, "plateau") as twin,
    ):
        for ws in (stage, twin):
            _report(ws)
        assert len(_until(booth, lambda s: s["presents"])["presents"]) == 1
        _send(booth, "retard", "g1")
        _until(twin, _theirs("g1"))
        _report(stage, ["g1"], ["g1"])
        _until(twin, lambda s: s["autres"][0]["vu"])
        _send(stage, "pret", "p1")
        assert _until(twin, _mine("p1"))["autres"][0]["geste"] == "g1"  # le sien, pas celui d'un autre


def test_projects_do_not_cross_and_signals_are_apart(client, view):
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    elsewhere = _view(client, "Plateau", project=other)
    with _screen(client, view, "Régie") as booth, _screen(client, elsewhere, "Plateau") as abroad:
        _report(abroad)
        _send(booth, "pret", "g1")
        assert _until(booth, _mine("g1"))["presents"] == []
        assert [abroad.receive_json()["autres"] for _ in range(2)] == [[], []]
    assert client.get("/api/signaux/postes").json() == []


def test_the_message_of_a_renamed_post_goes_away(client, view):
    """Il ne pourrait plus être retiré : personne n'envoie plus sous ce nom."""
    [booth_widget, _] = client.get(f"/api/views/{view}").json()["widgets"]
    with _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as stage:
        _send(booth, "attends", "g1")
        _until(stage, _theirs("g1"))
        client.patch(f"/api/widgets/{booth_widget['id']}", json={"style": {"label": "Pupitre"}})
        _until(stage, _theirs())
