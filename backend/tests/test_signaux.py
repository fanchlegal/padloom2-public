"""Pack `signaux` : un signal arrive au bon poste, et un ancien ne passe jamais pour un nouveau."""

import json
import socket
import time

import pytest

from packs.signaux import network, signals
from packs.verrou import guard


@pytest.fixture(autouse=True)
def _rest(monkeypatch):
    monkeypatch.setattr(signals, "_signals", {})
    monkeypatch.setattr(signals, "_pages", set())
    guard._locked = False
    yield
    guard._locked = False


def _view(client, project: int = 1) -> int:
    return client.post("/api/views", json={"name": "Régie", "project_id": project}).json()["id"]


def _post(client, view: int, name: str, kind: str = "signal") -> int:
    widget = {"view_id": view, "kind": kind, "style": {"label": name}}
    return client.post("/api/widgets", json=widget).json()["id"]


def _booth(client, view: int, name: str = "Cour"):
    return client.websocket_connect(f"/ws/signaux/regie?vue={view}&poste={name}")


def _phone(client, name: str = "Cour", project: int = 1, tel: str = "a"):
    return client.websocket_connect(f"/ws/signaux/telephone?projet={project}&poste={name}&tel={tel}")


def _until(ws, **expected) -> dict:
    """Le premier état qui correspond. Il en part un par seconde au moins, dont des intermédiaires."""
    for _ in range(12):
        state = ws.receive_json()
        if all(state[key] == value for key, value in expected.items()):
            return state
    raise AssertionError(f"jamais reçu {expected}, dernier : {state}")


def _order(ws, signal: str, geste: str, late: float = 0.0) -> None:
    ws.send_json({"signal": signal, "geste": geste, "t": time.monotonic() - late})


def _report(ws, geste: str = "", pret: str = "", visible: bool = True) -> None:
    ws.send_json({"visible": visible, "geste": geste, "pret": pret})


def test_the_whole_exchange_with_the_show_locked(client):
    view = _view(client)
    _post(client, view, "Cour")
    assert client.put("/api/verrou", json={"verrouille": True}).status_code == 200
    with _booth(client, view) as booth, _phone(client) as phone:
        assert _until(booth, signal="repos")["telephones"] == 0
        _report(phone)
        _until(booth, telephones=1)

        _order(booth, "prepare", "g1")
        assert _until(phone, geste="g1")["signal"] == "prepare"
        assert _until(booth, geste="g1", recus=0)["prets"] == 0
        _report(phone, "g1")
        _until(booth, recus=1, prets=0)
        _report(phone, "g1", pret="g1")
        _until(booth, prets=1)
        assert _until(phone, pret=True)["geste"] == "g1"

        _order(booth, "top", "g2")
        # Le « Prêt » d'avant ne vaut pas pour ce signal, et le téléphone peut encore le répéter.
        _report(phone, "g1", pret="g1")
        assert _until(booth, geste="g2")["prets"] == 0
        _until(phone, geste="g2", signal="top", pret=False, existe=True)

        _order(booth, "repos", "g3")
        _until(phone, signal="repos", geste="g3")


def test_a_reloaded_phone_finds_the_signal_its_age_and_its_answer(client, monkeypatch):
    view = _view(client)
    _post(client, view, "Cour")
    with _booth(client, view) as booth:
        _order(booth, "prepare", "g1")
        _until(booth, geste="g1")
        with _phone(client) as phone:
            _until(phone, geste="g1", pret=False)
            _report(phone, "g1", pret="g1")
            _until(booth, prets=1)
        # Fermé : il n'est plus compté, et son « Prêt » non plus.
        assert _until(booth, telephones=0)["prets"] == 0
        signals._signals[signals.post(1, "Cour")].at -= 90
        with _phone(client) as phone:
            assert _until(phone, geste="g1", pret=True)["depuis"] >= 90
            _report(phone, "g1")
            _until(booth, telephones=1, prets=1)


def test_an_order_stuck_in_the_network_is_not_carried_out(client):
    view = _view(client)
    _post(client, view, "Cour")
    with _booth(client, view) as booth:
        _order(booth, "top", "vieux", late=signals.LATE + 1)
        booth.send_text("n'importe quoi")
        booth.send_json({"signal": "danse", "geste": "x", "t": 0})
        _order(booth, "prepare", "g1")
        _until(booth, geste="g1")
        assert signals._signals[signals.post(1, "Cour")].signal == "prepare"
        _order(booth, "top", "vieux", late=signals.LATE + 1)
        assert booth.receive_json()["geste"] == "g1"


def test_two_phones_answer_each_for_itself(client):
    view = _view(client)
    _post(client, view, "Cour")
    with _booth(client, view) as booth, _phone(client, tel="a") as a, _phone(client, tel="b") as b:
        _order(booth, "prepare", "g1")
        _report(a, "g1", pret="g1")
        _report(b, "g1")
        _until(booth, telephones=2, recus=2, prets=1)
        assert _until(b, geste="g1")["pret"] is False
        _report(b, "g1", pret="g1")
        _until(booth, prets=2)


def test_an_old_answer_does_not_count_for_the_next_signal(client):
    view = _view(client)
    _post(client, view, "Cour")
    with _booth(client, view) as booth, _phone(client) as phone:
        _order(booth, "prepare", "g1")
        _until(phone, geste="g1")
        _order(booth, "prepare", "g2")
        _until(phone, geste="g2")
        _report(phone, "g1", pret="g1")  # le doigt a touché juste avant le second envoi
        _until(booth, geste="g2", telephones=1)
        assert signals._signals[signals.post(1, "Cour")].ready == set()
        _report(phone, "g2", pret="g2")
        _until(booth, geste="g2", prets=1)


def test_a_hidden_or_silent_phone_is_not_counted(client):
    view = _view(client)
    _post(client, view, "Cour")
    with _booth(client, view) as booth, _phone(client) as phone:
        _report(phone)
        _until(booth, telephones=1)
        hidden_at = time.monotonic()
        _report(phone, visible=False)  # écran éteint
        _until(booth, telephones=0)
        assert time.monotonic() - hidden_at < 1  # dit tout de suite, sans attendre le silence
        _report(phone)
        _until(booth, telephones=1)
        for page in signals._pages:
            page.heard -= signals.SILENCE  # wifi perdu : la liaison reste ouverte, plus rien n'arrive
        _until(booth, telephones=0)


def test_posts_do_not_cross_but_the_same_name_in_two_views_is_one_post(client):
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    first, second, elsewhere = _view(client), _view(client), _view(client, other)
    for view, name in ((first, "Cour"), (first, "Jardin"), (second, " cour "), (elsewhere, "Cour")):
        _post(client, view, name)
    with (
        _booth(client, first) as booth,
        _booth(client, second, "cour") as twin,
        _phone(client, "Jardin") as garden,
        _phone(client, "Cour", other) as abroad,
    ):
        _order(booth, "top", "g1")
        _until(twin, geste="g1", signal="top")
        for untouched in (garden, abroad):
            assert [untouched.receive_json()["signal"] for _ in range(2)] == ["repos", "repos"]


def test_the_list_of_posts(client):
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    view = _view(client)
    for name in ("Jardin", "Cour", "cour ", "", "  "):
        _post(client, view, name)
    _post(client, view, "Un pad", kind="pad")
    _post(client, _view(client, other), "Cour")
    assert client.get("/api/signaux/postes").json() == [
        {"projet_id": other, "projet": "Autre", "nom": "Cour"},
        {"projet_id": 1, "projet": "Défaut", "nom": "Cour"},
        {"projet_id": 1, "projet": "Défaut", "nom": "Jardin"},
    ]


def test_a_renamed_post_is_said_to_the_phone(client):
    widget = _post(client, _view(client), "Cour")
    with _phone(client) as phone:
        _until(phone, existe=True)
        client.patch(f"/api/widgets/{widget}", json={"style": {"label": "Lointain"}})
        _until(phone, existe=False)


def test_a_silent_page_still_hears_the_server(client):
    """Un silence veut dire « liaison morte » : l'état part même quand rien ne change."""
    with _phone(client) as phone:
        times = [json.loads(phone.receive_text())["t"] for _ in range(3)]
    assert times == sorted(times) and times[-1] - times[0] >= signals.BEAT


def test_the_network_address_is_only_given_when_something_answers_there(client, monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as listening, socket.create_server(("127.0.0.1", 0)) as gone:
        port, dead = listening.getsockname()[1], gone.getsockname()[1]
        gone.close()
        monkeypatch.setattr(network, "_lan_ip", lambda: "127.0.0.1")
        assert network.reachable([dead, port]) == {"ip": "127.0.0.1", "port": port}
        assert network.reachable([0, None, dead]) == {"ip": "127.0.0.1", "port": None}
        assert client.get(f"/api/signaux/reseau?port={port}").json() == {"ip": "127.0.0.1", "port": port}
        assert client.get("/api/signaux/reseau?port=99999").status_code == 422


def test_without_any_network_there_is_no_address_and_no_error(client, monkeypatch):
    def nothing(*_):
        raise OSError

    monkeypatch.setattr(network, "_lan_ip", lambda: None)
    monkeypatch.setattr(network.socket, "getaddrinfo", nothing)
    assert client.get("/api/signaux/reseau").json() == {"ip": None, "port": None}


def test_a_network_without_a_router_is_still_found(monkeypatch):
    monkeypatch.setattr(network, "_lan_ip", lambda: None)
    found = [(2, 1, 6, "", (ip, 0)) for ip in ("127.0.0.1", "10.0.0.4")]
    monkeypatch.setattr(network.socket, "getaddrinfo", lambda *_: found)
    monkeypatch.setattr(network, "_answers", lambda ip, port: ip == "10.0.0.4")
    assert network.reachable([8000]) == {"ip": "10.0.0.4", "port": 8000}
