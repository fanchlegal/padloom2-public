def test_create_and_get_device(client):
    resp = client.post(
        "/api/devices",
        json={"name": "Univers 1", "kind": "dmx_artnet", "config": {"host": "192.168.1.50", "universe": 0}},
    )
    assert resp.status_code == 201
    device_id = resp.json()["id"]

    resp = client.get(f"/api/devices/{device_id}")
    assert resp.status_code == 200
    assert resp.json()["config"] == {"host": "192.168.1.50", "universe": 0}


def test_get_unknown_device_returns_404(client):
    assert client.get("/api/devices/999").status_code == 404


def test_unknown_device_kind_is_accepted_and_simply_has_no_transport(client):
    # `Device.kind` est une chaîne libre depuis R3 : c'est un pack qui apporte le transport,
    # donc le noyau ne peut pas dire si un kind existe. Un kind sans transport est créé mais
    # n'enverra rien — R4 rendra ça vérifiable, en validant contre les transports enregistrés.
    resp = client.post("/api/devices", json={"name": "?", "kind": "not_a_kind"})
    assert resp.status_code == 201
    assert resp.json()["kind"] == "not_a_kind"


def test_list_midi_ports_returns_real_system_ports(client):
    # Appel réel à mido/rtmidi (pas de mock) : sur cette machine de dev, aucun
    # port MIDI n'est branché (cf. .dev/DECISIONS.md DEC-08), donc la liste est
    # vide ici, mais l'appel doit réussir et renvoyer une liste de noms.
    resp = client.get("/api/midi/ports")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_list_serial_ports_returns_real_system_ports(client):
    resp = client.get("/api/dmx/ports")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_midi_learn_times_out_without_a_message(client, monkeypatch):
    monkeypatch.setattr("packs.midi.transport.start_listening", lambda *a, **k: None)
    device_id = client.post(
        "/api/devices", json={"name": "APC", "kind": "midi", "config": {"port_name": "Fake Port"}}
    ).json()["id"]

    resp = client.post(f"/api/midi/devices/{device_id}/learn", params={"timeout": 0.05})
    assert resp.status_code == 408


def test_midi_learn_resolves_with_the_next_real_press_via_a_background_thread(client, monkeypatch):
    # `client.post` bloque le thread du test jusqu'à la réponse : le message
    # est injecté depuis un vrai thread séparé pendant que la requête HTTP
    # attend, exactement comme le ferait rtmidi en conditions réelles.
    import threading
    import time

    import mido

    monkeypatch.setattr("packs.midi.transport.start_listening", lambda *a, **k: None)
    device_id = client.post(
        "/api/devices", json={"name": "APC", "kind": "midi", "config": {"port_name": "Fake Port"}}
    ).json()["id"]

    def inject():
        time.sleep(0.2)
        from packs.midi import dispatch as midi_dispatch

        midi_dispatch._on_message("Fake Port", mido.Message("note_on", note=10, velocity=100, channel=1))

    threading.Thread(target=inject).start()

    resp = client.post(f"/api/midi/devices/{device_id}/learn", params={"timeout": 3.0})
    assert resp.status_code == 200
    assert resp.json() == {
        "device_id": device_id,
        "message": "note",
        "note": 10,
        "controller": None,
        "channel": 1,
    }


def test_midi_learn_rejects_non_midi_device(client):
    device_id = client.post(
        "/api/devices", json={"name": "Univers", "kind": "dmx_artnet", "config": {"host": "127.0.0.1"}}
    ).json()["id"]

    resp = client.post(f"/api/midi/devices/{device_id}/learn")
    assert resp.status_code == 400


def test_update_and_delete_device(client):
    device_id = client.post(
        "/api/devices", json={"name": "QLab", "kind": "osc", "config": {"host": "192.168.1.20", "port": 53000}}
    ).json()["id"]

    resp = client.patch(f"/api/devices/{device_id}", json={"name": "QLab principal"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "QLab principal"
    assert resp.json()["config"] == {"host": "192.168.1.20", "port": 53000}

    resp = client.delete(f"/api/devices/{device_id}")
    assert resp.status_code == 204
    assert client.get(f"/api/devices/{device_id}").status_code == 404


def test_list_devices_scoped_to_project(client):
    other_project_id = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    client.post("/api/devices", json={"name": "Univers 1", "kind": "dmx_artnet", "config": {}})
    client.post(
        "/api/devices",
        json={"name": "Univers 2", "kind": "dmx_artnet", "config": {}, "project_id": other_project_id},
    )

    resp = client.get("/api/devices?project_id=1")
    assert {d["name"] for d in resp.json()} == {"Univers 1"}

    resp = client.get(f"/api/devices?project_id={other_project_id}")
    assert {d["name"] for d in resp.json()} == {"Univers 2"}
