"""Pack `signaux` : les messages et le bouton « Problème » sur le téléphone des coulisses."""

import time

import pytest

from packs.signaux import messages, signals
from packs.verrou import guard


@pytest.fixture(autouse=True)
def _empty(monkeypatch):
    monkeypatch.setattr(messages, "_sent", {})
    monkeypatch.setattr(messages, "_problems", {})
    monkeypatch.setattr(messages, "_screens", set())
    monkeypatch.setattr(signals, "_signals", {})
    monkeypatch.setattr(signals, "_pages", set())
    guard._locked = False
    yield
    guard._locked = False


@pytest.fixture
def view(client) -> int:
    """Comme *Théâtre* et *Coulisses* : « Plateau » et « Régie » sont à la fois signal et messages."""
    view = client.post("/api/views", json={"name": "Vue", "project_id": 1}).json()["id"]
    for kind, name in [
        ("messages", "Régie"), ("messages", "Plateau"),
        ("signal", "Régie"), ("signal", "Plateau"), ("signal", "Cour"),
    ]:
        client.post("/api/widgets", json={"view_id": view, "kind": kind, "style": {"label": name}})
    return view


def _screen(client, view: int, name: str):
    return client.websocket_connect(f"/ws/signaux/messages?vue={view}&poste={name}")


def _phone(client, name: str, tel: str = "a"):
    return client.websocket_connect(f"/ws/signaux/telephone?projet=1&poste={name}&tel={tel}")


def _send(ws, message: str, geste: str, late: float = 0.0, **more) -> None:
    ws.send_json({"message": message, "geste": geste, "t": time.monotonic() - late, **more})


def _report(ws, affiche=(), vu=(), visible: bool = True) -> None:
    ws.send_json({"visible": visible, "affiche": list(affiche), "vu": list(vu)})


def _phone_report(ws, affiche=(), vu=(), visible: bool = True, geste: str = "", pret: str = "") -> None:
    ws.send_json({"visible": visible, "geste": geste, "pret": pret, "affiche": list(affiche), "vu": list(vu)})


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


def test_a_message_reaches_the_phone_and_only_a_finger_says_seen(client, view):
    assert client.put("/api/verrou", json={"verrouille": True}).status_code == 200
    with _screen(client, view, "Régie") as booth, _phone(client, "Cour") as phone:
        assert phone.receive_json()["existe"]
        phone.send_json({"visible": True, "geste": ""})  # une page d'avant les messages
        booth_sees = [booth.receive_json()["presents"] for _ in range(2)]
        assert booth_sees == [[], []]
        _phone_report(phone)
        _until(booth, lambda s: s["presents"] == ["Cour"])
        _send(booth, "attends", "g1")
        [got] = _until(phone, _theirs("g1"))["autres"]
        assert (got["de"], got["message"], got["vu"]) == ("Régie", "attends", False)
        _phone_report(phone, ["g1"])
        _until(booth, _mine("g1", affiche=["Cour"], vus=[]))
        _phone_report(phone)  # un signal passe devant : le message n'est plus à l'écran
        _until(booth, _mine("g1", affiche=[], vus=[]))
        _phone_report(phone, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Cour"]))
        assert _until(phone, lambda s: s["autres"][0]["vu"])
        _phone_report(phone, visible=False)
        _until(booth, lambda s: s["presents"] == [])


def test_a_tablet_and_two_phones_at_one_post_each_count(client, view):
    with (
        _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as tablet,
        _phone(client, "Plateau", "a") as one, _phone(client, "plateau", "b") as two,
    ):
        _report(tablet)
        _phone_report(one)
        _phone_report(two)
        _until(booth, lambda s: s["presents"] == ["Plateau"])
        _send(booth, "attends", "g1")
        _until(one, _theirs("g1"))
        _report(tablet, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Plateau (1 sur 3)"]))
        assert _until(one, _theirs("g1"))["autres"][0]["vu"] is False  # la tablette ne répond pas pour lui
        _phone_report(one, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Plateau (2 sur 3)"]))
        _phone_report(two, ["g1"], ["g1"])
        _until(booth, _mine("g1", vus=["Plateau"], affiche=["Plateau"]))


def test_a_phone_is_not_facing_its_own_post(client, view):
    """Un téléphone posé en régie ne reçoit pas les messages de la régie, et ne la rassure pas."""
    with _screen(client, view, "Régie") as booth, _phone(client, "Régie") as phone:
        _phone_report(phone)
        _send(booth, "attends", "g1")
        assert _until(booth, _mine("g1"))["presents"] == []
        assert [phone.receive_json()["autres"] for _ in range(2)] == [[], []]


def test_a_problem_keeps_its_own_place_and_the_phone_reads_who_saw_it(client, view):
    with (
        _screen(client, view, "Régie") as booth, _screen(client, view, "Plateau") as tablet,
        _phone(client, "Plateau") as phone, _phone(client, "Cour") as other,
    ):
        _report(booth)
        _phone_report(phone)
        _phone_report(other)
        assert _until(phone, lambda s: s["presents"] == ["Régie"])["ecrans"]
        _send(phone, "probleme", "p1")
        _send(tablet, "pret", "g1")
        got = _until(booth, _theirs("g1", "p1"))["autres"]
        assert [m["de"] for m in got] == ["Plateau", "Plateau (téléphone)"]
        _until(tablet, lambda s: _theirs("p1")(s) and _mine("g1", message="pret")(s))
        assert _until(other, _theirs("g1"))  # jamais le « Problème » d'un autre téléphone
        _report(booth, ["g1", "p1"])
        _until(phone, _mine("p1", affiche=["Régie"], vus=[]))
        _phone_report(other, ["p1"], ["p1"])  # et il ne peut pas répondre à la place de la régie
        _report(booth, ["g1", "p1"], ["p1"])
        _until(phone, _mine("p1", vus=["Régie"]))


def test_a_problem_is_withdrawn_from_any_phone_of_the_post_but_never_by_mistake(client, view):
    with (
        _screen(client, view, "Régie") as booth,
        _phone(client, "Cour", "a") as one, _phone(client, "Cour", "b") as two,
    ):
        _send(one, "probleme", "p1")
        _until(two, _mine("p1", message="probleme"))
        _send(two, "probleme", "p2")
        _until(one, _mine("p2"))
        _send(one, "", "r1", vise="p1")  # retirait le premier : le second reste
        _send(one, "attends", "x")  # un téléphone n'envoie que « Problème »
        assert [_until(booth, _theirs("p2"))["autres"][0]["geste"] for _ in range(2)] == ["p2", "p2"]
        _send(one, "", "r2", vise="p2")
        _until(booth, _theirs())
        _until(two, _mine("r2", message=""))


def test_a_problem_stuck_in_the_network_never_arrives_and_a_reload_finds_it(client, view):
    with _screen(client, view, "Régie") as booth:
        with _phone(client, "Cour") as phone:
            _send(phone, "probleme", "vieux", late=signals.LATE + 1)
            _send(phone, "probleme", "p1")
            _until(booth, _theirs("p1"))
            _send(phone, "", "r", late=signals.LATE + 1, vise="p1")
        messages._problems[signals.post(1, "Cour")].at -= 90
        with _phone(client, "Cour", "neuf") as phone:
            assert _until(phone, _mine("p1", message="probleme"))["moi"]["depuis"] >= 90


def test_a_finger_stuck_in_the_network_answers_nothing(client, view):
    with _screen(client, view, "Régie") as booth, _phone(client, "Cour") as phone:
        _send(booth, "attends", "g1")
        _until(phone, _theirs("g1"))
        late = time.monotonic() - signals.LATE - 1
        stuck = {"visible": True, "geste": "", "affiche": ["g1"], "vu": ["g1"], "t": late}
        phone.send_json(stuck)
        assert [booth.receive_json()["presents"] for _ in range(3)][-1] == []
        phone.send_json(stuck | {"t": time.monotonic()})
        _until(booth, _mine("g1", vus=["Cour"]))


def test_the_problem_of_a_deleted_post_goes_away(client, view):
    cour = client.get(f"/api/views/{view}").json()["widgets"][-1]["id"]
    with _screen(client, view, "Régie") as booth, _phone(client, "Cour") as phone:
        _phone_report(phone)
        _send(phone, "probleme", "p1")
        _until(booth, lambda s: _theirs("p1")(s) and s["presents"] == ["Cour"])
        client.delete(f"/api/widgets/{cour}")
        _until(booth, lambda s: _theirs()(s) and s["presents"] == [])


def test_without_a_messages_widget_the_phone_knows_a_problem_would_go_nowhere(client):
    view = client.post("/api/views", json={"name": "Vue", "project_id": 1}).json()["id"]
    client.post("/api/widgets", json={"view_id": view, "kind": "signal", "style": {"label": "Cour"}})
    with _phone(client, "Cour") as phone:
        assert phone.receive_json()["ecrans"] is False
