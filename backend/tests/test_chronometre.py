"""Le chronomètre de représentation : un temps par projet, tenu par le serveur, gardé au redémarrage."""

import pytest

from packs.base import chronometre
from packs.verrou import guard


@pytest.fixture
def clock(monkeypatch):
    """L'heure du serveur, qu'on avance à la main : `clock[0] += 60`."""
    now = [1_000_000.0]

    class _Time:
        time = staticmethod(lambda: now[0])

    monkeypatch.setattr(chronometre, "time", _Time)
    yield now
    chronometre._runs.clear()


def _view(client, project_id: int = 1) -> str:
    view = client.post("/api/views", json={"name": "Régie", "project_id": project_id}).json()
    return f"/api/chronometre/{view['id']}"


def _state(running: bool, seconds: float) -> dict:
    return {"en_marche": running, "secondes": seconds}


def test_start_stop_resume_and_reset(client, clock):
    chrono = _view(client)
    assert client.get(chrono).json() == _state(False, 0)
    assert client.post(f"{chrono}/start").json() == _state(True, 0)
    clock[0] += 60
    assert client.post(f"{chrono}/stop").json() == _state(False, 60)
    clock[0] += 600  # l'arrêt n'est pas compté
    assert client.post(f"{chrono}/start").json() == _state(True, 60)
    clock[0] += 5
    assert client.get(chrono).json() == _state(True, 65)
    client.post(f"{chrono}/stop")
    assert client.post(f"{chrono}/reset").json() == _state(False, 0)


def test_two_screens_pressing_together_change_nothing_twice(client, clock):
    chrono = _view(client)
    client.post(f"{chrono}/start")
    clock[0] += 60
    assert client.post(f"{chrono}/start").json() == _state(True, 60)
    assert client.post(f"{chrono}/reset").json() == _state(True, 60)  # jamais en marche
    client.post(f"{chrono}/stop")
    clock[0] += 60
    assert client.post(f"{chrono}/stop").json() == _state(False, 60)


def test_every_view_of_a_project_shows_the_same_time_and_no_other_project(client, clock):
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    light, sound, elsewhere = _view(client), _view(client), _view(client, other)
    client.post(f"{light}/start")
    clock[0] += 30
    assert client.get(sound).json() == _state(True, 30)
    assert client.get(elsewhere).json() == _state(False, 0)


def test_unknown_view_or_action_is_refused(client):
    assert client.get("/api/chronometre/999").status_code == 404
    assert client.post(f"{_view(client)}/pause").status_code == 422


def test_it_keeps_counting_through_a_restart(monkeypatch, tmp_path, clock):
    monkeypatch.setattr(chronometre, "_file", lambda: tmp_path / "chronometres.json")
    chronometre.act(1, "start")
    chronometre.act(2, "start")
    clock[0] += 10
    chronometre.act(2, "stop")
    chronometre._runs.clear()
    clock[0] += 50
    chronometre.load()
    assert chronometre.read(1) == (True, 60)
    assert chronometre.read(2) == (False, 10)


@pytest.mark.parametrize("content", ["", "[]", '{"1": 3}', '{"1": {"depart": "x", "avant": 0}}'])
def test_an_unreadable_file_starts_from_zero(monkeypatch, tmp_path, content):
    file = tmp_path / "chronometres.json"
    file.write_text(content)
    monkeypatch.setattr(chronometre, "_file", lambda: file)
    chronometre.load()
    assert chronometre.read(1) == (False, 0)


def test_a_folder_that_cannot_be_written_counts_anyway_and_says_so(client, clock, monkeypatch, tmp_path):
    chrono = _view(client)
    monkeypatch.setattr(chronometre, "_file", lambda: tmp_path / "absent" / "chronometres.json")
    answer = client.post(f"{chrono}/start")
    assert answer.status_code == 507 and "redémarre" in answer.json()["detail"]
    clock[0] += 5
    assert client.get(chrono).json() == _state(True, 5)


def test_it_works_from_the_player_while_the_show_is_locked(client, clock, monkeypatch):
    chrono = _view(client)
    monkeypatch.setattr(guard, "_locked", True)
    player = {"referer": "http://regie.local:8000/player/1"}
    assert client.post(f"{chrono}/start", headers=player).status_code == 200
    assert client.post(f"{chrono}/stop", headers=player).status_code == 200
    assert client.post(f"{chrono}/reset", headers=player).status_code == 200
