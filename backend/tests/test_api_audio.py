def test_list_output_devices_via_api(client):
    resp = client.get("/api/audio/output-devices")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_get_and_set_output_device_via_api(client):
    resp = client.get("/api/audio/output-device")
    assert resp.status_code == 200
    assert resp.json() == {"device": None}

    resp = client.put("/api/audio/output-device", json={"device": 1})
    assert resp.status_code == 200
    assert resp.json() == {"device": 1}

    resp = client.get("/api/audio/output-device")
    assert resp.json() == {"device": 1}

    client.put("/api/audio/output-device", json={"device": None})  # remise à zéro


def test_list_channels_scans_all_block_flows(client):
    view_id = client.post("/api/views", json={"name": "Live"}).json()["id"]
    widget_id = client.post("/api/widgets", json={"view_id": view_id, "kind": "pad"}).json()["id"]
    graph = {
        "nodes": [
            {"id": "t1", "type": "trigger"},
            {"id": "a1", "type": "audio_output", "data": {"file": "x.mp3", "channel": "ambiance"}},
            {"id": "x1", "type": "audio_stop", "data": {"channel": "cues"}},
        ],
        "edges": [],
    }
    client.put(f"/api/widgets/{widget_id}/block-flow", json={"graph_data": graph})

    resp = client.get("/api/audio/channels")
    assert resp.status_code == 200
    assert {"ambiance", "cues"} <= set(resp.json())


def test_list_files_via_api(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    (tmp_path / "boom.wav").write_bytes(b"")

    resp = client.get("/api/audio/files")
    assert resp.status_code == 200
    body = resp.json()
    assert body["entries"] == [{"name": "boom.wav", "path": "boom.wav", "is_dir": False}]


def test_list_files_rejects_traversal_via_api(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "audio")
    (tmp_path / "audio").mkdir()

    resp = client.get("/api/audio/files", params={"dir": "../../etc"})
    assert resp.status_code == 400


def test_upload_file_via_api_saves_and_returns_the_new_entry(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    resp = client.post(
        "/api/audio/files/upload",
        files={"file": ("Mon Son.wav", b"contenu-reel", "audio/wav")},
    )

    assert resp.status_code == 201
    assert resp.json() == {"name": "Mon_Son.wav", "path": "Mon_Son.wav", "is_dir": False}
    assert (tmp_path / "Mon_Son.wav").read_bytes() == b"contenu-reel"

    # Le fichier importé apparaît dans le browser, comme n'importe quel autre fichier.
    listing = client.get("/api/audio/files").json()
    assert {"name": "Mon_Son.wav", "path": "Mon_Son.wav", "is_dir": False} in listing["entries"]


def test_upload_file_via_api_rejects_unsupported_extension(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    resp = client.post(
        "/api/audio/files/upload",
        files={"file": ("script.exe", b"x", "application/octet-stream")},
    )

    assert resp.status_code == 415
    assert list(tmp_path.iterdir()) == []


def test_upload_file_via_api_rejects_oversized_file(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(audio_files, "_MAX_UPLOAD_BYTES", 10)

    resp = client.post(
        "/api/audio/files/upload",
        files={"file": ("son.mp3", b"x" * 11, "audio/mpeg")},
    )

    assert resp.status_code == 413


def _write_test_tone(path, seconds: float = 0.5, samplerate: int = 8000) -> None:
    import numpy as np
    import soundfile as sf

    t = np.linspace(0, seconds, int(seconds * samplerate), endpoint=False)
    tone = 0.5 * np.sin(2 * np.pi * 440 * t)
    sf.write(str(path), tone, samplerate)


def test_get_waveform_via_api_returns_normalized_bars(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    _write_test_tone(tmp_path / "tone.wav")

    resp = client.get("/api/audio/waveform", params={"file": "tone.wav", "bars": 10})

    assert resp.status_code == 200
    bars = resp.json()["bars"]
    assert len(bars) == 10
    assert max(bars) == 1.0  # normalisé sur le pic
    assert all(0.0 <= v <= 1.0 for v in bars)


def test_get_waveform_via_api_404s_on_missing_file(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    resp = client.get("/api/audio/waveform", params={"file": "absent.wav"})

    assert resp.status_code == 404


def test_get_metadata_via_api_returns_technical_info(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    _write_test_tone(tmp_path / "tone.wav", seconds=1.0, samplerate=8000)

    resp = client.get("/api/audio/metadata", params={"file": "tone.wav"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["filename"] == "tone.wav"
    assert body["samplerate"] == 8000
    assert body["duration"] == 1.0


def test_get_metadata_via_api_404s_on_missing_file(client, tmp_path, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    resp = client.get("/api/audio/metadata", params={"file": "absent.wav"})

    assert resp.status_code == 404


def test_seek_via_api_forwards_channel_and_seconds(client, monkeypatch):
    from packs.audio import engine as audio, files as audio_files

    calls = []
    monkeypatch.setattr(audio, "seek", lambda channel, seconds: calls.append((channel, seconds)))

    resp = client.post("/api/audio/seek", json={"channel": "principal", "seconds": 12.5})

    assert resp.status_code == 200
    assert calls == [("principal", 12.5)]


def test_seek_via_api_on_inactive_channel_is_a_noop(client):
    # Pas de lecture en cours sur ce canal : ne doit jamais lever (cliquer sur
    # une forme d'onde après la fin d'une lecture reste un geste normal).
    resp = client.post("/api/audio/seek", json={"channel": "jamais-utilisé", "seconds": 3})

    assert resp.status_code == 200


def test_create_folder_then_upload_into_it(client, tmp_path, monkeypatch):
    from packs.audio import files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    resp = client.post("/api/audio/files/folder", data={"dir": "", "name": "Ambiances"})
    assert resp.status_code == 201
    assert resp.json() == {"name": "Ambiances", "path": "Ambiances", "is_dir": True}

    resp = client.post(
        "/api/audio/files/upload",
        data={"dir": "Ambiances"},
        files={"file": ("pluie.wav", b"x", "audio/wav")},
    )
    assert resp.json() == {"name": "pluie.wav", "path": "Ambiances/pluie.wav", "is_dir": False}
    assert (tmp_path / "Ambiances" / "pluie.wav").exists()


def test_create_folder_rejects_traversal(client, tmp_path, monkeypatch):
    from packs.audio import files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)

    assert client.post("/api/audio/files/folder", data={"dir": "", "name": ".."}).status_code == 400
    assert client.post("/api/audio/files/folder", data={"dir": "../..", "name": "x"}).status_code == 400
    assert client.post("/api/audio/files/folder", data={"dir": "", "name": "a/b"}).status_code == 400


def test_rename_move_and_delete(client, tmp_path, monkeypatch):
    from packs.audio import files as audio_files

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    (tmp_path / "Sons").mkdir()
    (tmp_path / "a.wav").write_bytes(b"x")

    r = client.post("/api/audio/files/move", data={"path": "a.wav", "dir": "", "name": "b.wav"})
    assert r.json()["path"] == "b.wav"
    r = client.post("/api/audio/files/move", data={"path": "b.wav", "dir": "Sons"})
    assert r.json() == {"name": "b.wav", "path": "Sons/b.wav", "is_dir": False}
    assert (tmp_path / "Sons" / "b.wav").exists()

    # refus : extension perdue, écrasement, dossier dans lui-même, traversal
    assert client.post("/api/audio/files/move", data={"path": "Sons/b.wav", "dir": "Sons", "name": "b.txt"}).status_code == 415
    (tmp_path / "b.wav").write_bytes(b"y")
    assert client.post("/api/audio/files/move", data={"path": "b.wav", "dir": "Sons"}).status_code == 409
    (tmp_path / "Sons" / "Sub").mkdir()
    assert client.post("/api/audio/files/move", data={"path": "Sons", "dir": "Sons/Sub"}).status_code == 400
    assert client.post("/api/audio/files/move", data={"path": "../x", "dir": ""}).status_code == 400

    # suppression : dossier non vide refusé, fichier puis dossier vide OK
    assert client.delete("/api/audio/files", params={"path": "Sons"}).status_code == 409
    assert client.delete("/api/audio/files", params={"path": "Sons/b.wav"}).status_code == 204
    assert client.delete("/api/audio/files", params={"path": "Sons/Sub"}).status_code == 204
    assert client.delete("/api/audio/files", params={"path": "Sons"}).status_code == 204
    assert client.delete("/api/audio/files", params={"path": ".."}).status_code == 400
