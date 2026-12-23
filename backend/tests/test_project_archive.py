from schemas.project_archive import FORMAT_VERSION
import io
import json
import zipfile

from packs.dmx import transport as dmx
from packs.midi import transport as midi
from packs.audio import files as audio_files


def _post(client, path, body):
    resp = client.post(path, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _build_project(client) -> dict:
    """Un projet qui se référence de partout : périphérique, fixture, scène, séquence, vue, widget."""
    project = _post(client, "/api/projects", {"name": "Spectacle"})
    pid = project["id"]
    # Des ids « décalés » par un premier projet : l'import ne doit pas dépendre d'ids identiques.
    _post(client, "/api/devices", {"name": "Autre", "kind": "dmx_artnet", "config": {"host": "1.1.1.1"}, "project_id": 1})
    dmx = _post(client, "/api/devices", {"name": "Interface", "kind": "dmx_usb", "config": {"port": "/dev/cu.absent"}, "project_id": pid})
    pad = _post(client, "/api/devices", {"name": "Launchpad", "kind": "midi", "config": {"port_name": "LPX Absent Out"}, "project_id": pid})
    fixture = _post(client, "/api/entities/fixture", {"name": "Face", "project_id": pid, "data": {"device_id": dmx["id"], "base_channel": 5, "roles": {"dimmer": 0}}})
    scene = _post(client, "/api/entities/scene", {"name": "Look", "project_id": pid, "data": {"entries": [{"device_id": dmx["id"], "channel": 5, "value": 200}]}})
    sequence = _post(client, "/api/sequences", {
        "name": "Show", "project_id": pid,
        "tracks": [{"id": "p1", "name": "P1", "muted": False, "color": None}],
        "blocks": [
            {"id": "b1", "track_id": "p1", "name": "", "timing_mode": "absolute", "start": 0, "duration": 1, "relative_to": None, "relative_offset": 0,
             "type": "recall_scene", "config": {"scene_id": scene["id"]}},
            {"id": "b2", "track_id": "p1", "name": "", "timing_mode": "absolute", "start": 1, "duration": 3, "relative_to": None, "relative_offset": 0,
             "type": "audio_output", "config": {"file": "son.mp3", "channel": "principal"}},
        ],
    })
    view = _post(client, "/api/views", {"name": "Régie", "project_id": pid})
    widget = _post(client, "/api/widgets", {
        "view_id": view["id"], "kind": "pad", "layout": {"col": 0, "row": 0},
        "style": {"label": "Go", "fixture_id": fixture["id"]},
    })
    _post(client, "/api/bindings", {
        "widget_id": widget["id"], "kind": "midi",
        "config": {"device_id": pad["id"], "message": "note", "note": 11, "channel": 0},
    })
    graph = {
        "nodes": [
            {"id": "t", "type": "trigger", "data": {}},
            {"id": "a", "type": "recall_scene", "data": {"scene_id": scene["id"], "fade": 0}},
            {"id": "a2", "type": "recall_scene_up_down", "data": {"scene_id": scene["id"], "fade_up": 2, "fade_down": 6}},
            {"id": "b", "type": "play_sequence", "data": {"sequence_id": sequence["id"]}},
            {"id": "c", "type": "select_fixture", "data": {"fixture_ids": [fixture["id"]], "mode": "replace"}},
            {"id": "d", "type": "script", "data": {"code": "await pl.call(12, 'x')"}},
        ],
        "edges": [],
    }
    assert client.put(f"/api/widgets/{widget['id']}/block-flow", json={"graph_data": graph}).status_code == 200
    return {"project": pid, "dmx": dmx["id"], "pad": pad["id"], "fixture": fixture["id"], "scene": scene["id"], "sequence": sequence["id"]}


def _import(client, data: bytes):
    return client.post("/api/projects/import", files={"file": ("p.zip", data, "application/zip")})


def test_export_then_import_recreates_the_project_with_rewritten_references(client, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "source")
    (tmp_path / "source").mkdir()
    (tmp_path / "source" / "son.mp3").write_bytes(b"AUDIO")
    monkeypatch.setattr(midi, "list_device_ports", lambda: ["LPX Present Out", "APC mini mk2 Notes"])
    monkeypatch.setattr(dmx, "list_serial_ports", lambda: ["/dev/cu.usbserial-1"])
    ids = _build_project(client)

    resp = client.get(f"/api/projects/{ids['project']}/export")
    assert resp.status_code == 200 and resp.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(resp.content))
    assert sorted(archive.namelist()) == ["audio/son.mp3", "project.json"]

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "cible")  # « l'autre ordinateur »
    result = _import(client, resp.content)
    assert result.status_code == 201, result.text
    body = result.json()
    assert body["name"] == "Spectacle (import)" and body["project_id"] != ids["project"]
    assert body["counts"]["sons"] == 1 and (tmp_path / "cible" / "son.mp3").read_bytes() == b"AUDIO"
    issues = {p["kind"]: p for p in body["ports"]}  # ports introuvables ici, avec de quoi les remplacer
    assert issues["midi"]["missing"] == "LPX Absent Out" and issues["midi"]["suggestion"] == "LPX Present Out"
    assert issues["dmx_usb"]["missing"] == "/dev/cu.absent" and issues["dmx_usb"]["suggestion"] == "/dev/cu.usbserial-1"
    assert issues["midi"]["config"] == {"port_name": "LPX Absent Out"}
    assert any("numéro" in w for w in body["warnings"])  # pl.call(12) non réécrit

    new = body["project_id"]
    [device_dmx] = [d for d in client.get(f"/api/devices?project_id={new}").json() if d["kind"] == "dmx_usb"]
    [device_midi] = [d for d in client.get(f"/api/devices?project_id={new}").json() if d["kind"] == "midi"]
    assert device_dmx["id"] != ids["dmx"]
    [fixture] = client.get(f"/api/entities/fixture?project_id={new}").json()
    [scene] = client.get(f"/api/entities/scene?project_id={new}").json()
    [sequence] = client.get(f"/api/sequences?project_id={new}").json()
    assert fixture["device_id"] == device_dmx["id"] and fixture["base_channel"] == 5
    assert scene["entries"] == [{"device_id": device_dmx["id"], "channel": 5, "value": 200}]
    assert sequence["blocks"][0]["config"]["scene_id"] == scene["id"]
    assert sequence["blocks"][1]["config"]["file"] == "son.mp3"

    [view] = client.get(f"/api/views?project_id={new}").json()
    [widget] = client.get(f"/api/views/{view['id']}").json()["widgets"]
    assert widget["style"] == {"label": "Go", "fixture_id": fixture["id"]}
    [binding] = widget["bindings"]
    assert binding["kind"] == "midi"
    assert binding["config"]["device_id"] == device_midi["id"] and binding["config"]["note"] == 11
    nodes = {n["id"]: n["data"] for n in client.get(f"/api/widgets/{widget['id']}/block-flow").json()["graph_data"]["nodes"]}
    assert nodes["a2"] == {"scene_id": scene["id"], "fade_up": 2, "fade_down": 6}
    assert nodes["a"]["scene_id"] == scene["id"] and nodes["b"]["sequence_id"] == sequence["id"]
    assert nodes["c"]["fixture_ids"] == [fixture["id"]]

    # Le projet d'origine n'a pas bougé, et un second import ne l'écrase pas non plus.
    assert (
        client.get(f"/api/entities/scene?project_id={ids['project']}").json()[0]["entries"][0]["device_id"]
        == ids["dmx"]
    )
    again = _import(client, resp.content).json()
    assert again["name"] == "Spectacle (import 2)"


def test_import_empties_references_when_the_project_has_no_object_of_that_kind_left(client, monkeypatch, tmp_path):
    """BUG-094 : l'archive ne contient plus AUCUNE mémoire ni aucun projecteur, alors que des blocs et
    des widgets en citent encore. Ni refus de tout le projet, ni ancien numéro gardé : il pourrait
    désigner l'objet d'un autre projet."""
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(midi, "list_device_ports", lambda: [])  # jamais les vrais ports de la machine
    monkeypatch.setattr(dmx, "list_serial_ports", lambda: [])
    ids = _build_project(client)
    for kind in ("scene", "fixture"):
        assert client.delete(f"/api/entities/{kind}/{ids[kind]}").status_code == 204

    result = _import(client, client.get(f"/api/projects/{ids['project']}/export").content)
    assert result.status_code == 201, result.text
    body = result.json()
    new = body["project_id"]
    [view] = client.get(f"/api/views?project_id={new}").json()
    [widget] = client.get(f"/api/views/{view['id']}").json()["widgets"]
    assert widget["style"] == {"label": "Go", "fixture_id": None}
    nodes = {n["id"]: n["data"] for n in client.get(f"/api/widgets/{widget['id']}/block-flow").json()["graph_data"]["nodes"]}
    assert nodes["a2"]["scene_id"] is None
    assert nodes["a"]["scene_id"] is None and nodes["c"]["fixture_ids"] == []
    [sequence] = client.get(f"/api/sequences?project_id={new}").json()
    assert sequence["blocks"][0]["config"]["scene_id"] is None
    assert nodes["b"]["sequence_id"] == sequence["id"]  # le reste est toujours réécrit
    assert any(f"scene {ids['scene']} absente" in w for w in body["warnings"])
    assert any(f"fixture_id » : référence {ids['fixture']} absente" in w for w in body["warnings"])


def test_import_survives_a_midi_port_without_a_name(client, monkeypatch, tmp_path):
    """BUG-150 : un appareil qui disparaît pendant la lecture des ports donne un nom `None`."""
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(midi.mido, "get_input_names", lambda: [None, "LPX Present Out"])
    monkeypatch.setattr(midi.mido, "get_output_names", lambda: [None])
    ids = _build_project(client)

    result = _import(client, client.get(f"/api/projects/{ids['project']}/export").content)
    assert result.status_code == 201, result.text
    [issue] = [p for p in result.json()["ports"] if p["kind"] == "midi"]
    assert issue["candidates"] == ["LPX Present Out"]


def test_import_renames_a_sound_that_already_exists_with_other_content(client, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "source")
    (tmp_path / "source").mkdir()
    (tmp_path / "source" / "son.mp3").write_bytes(b"NOUVEAU")
    monkeypatch.setattr(midi, "list_device_ports", lambda: [])
    ids = _build_project(client)
    data = client.get(f"/api/projects/{ids['project']}/export").content

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "cible")
    (tmp_path / "cible").mkdir()
    (tmp_path / "cible" / "son.mp3").write_bytes(b"ANCIEN")
    body = _import(client, data).json()

    assert (tmp_path / "cible" / "son.mp3").read_bytes() == b"ANCIEN"  # jamais écrasé
    [sequence] = client.get(f"/api/sequences?project_id={body['project_id']}").json()
    renamed = sequence["blocks"][1]["config"]["file"]
    assert renamed.startswith("son-") and (tmp_path / "cible" / renamed).read_bytes() == b"NOUVEAU"
    assert any("importé sous" in w for w in body["warnings"])


def test_export_takes_the_files_that_scripts_name(client, monkeypatch, tmp_path):
    source = tmp_path / "source"
    (source / "acte 1").mkdir(parents=True)
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", source)
    named = ["l'orage.wav", "acte 1/pluie.wav", "vent.wav", "nuit.wav", "son.mp3"]
    for name in [*named, "jamais.wav"]:
        (source / name).write_bytes(name.encode())
    (tmp_path / "dehors.wav").write_bytes(b"x")
    monkeypatch.setattr(midi, "list_device_ports", lambda: [])
    ids = _build_project(client)
    # Un nom dans le script de démarrage, un pad, une séquence et une macro.
    [view] = client.get(f"/api/views?project_id={ids['project']}").json()
    client.patch(f"/api/views/{view['id']}", json={"init_script": 'await pl.audio.play("l\'orage.wav")'})
    pad = client.post("/api/widgets", json={"view_id": view["id"], "kind": "pad"}).json()["id"]
    code = f"for n in ['acte 1/pluie.wav', 'absent.wav', '../dehors.wav', {str(tmp_path / 'dehors.wav')!r}]: pass"
    graph = {"nodes": [{"id": "s", "type": "script", "data": {"code": code}}], "edges": []}
    client.put(f"/api/widgets/{pad}/block-flow", json={"graph_data": graph})
    step = {"id": "b", "type": "script", "config": {"code": "x = 'vent.wav'"}, "track_id": "t", "start": 0}
    sequence = {"name": "Orage", "project_id": ids["project"], "tracks": [{"id": "t", "name": "T"}], "blocks": [step]}
    assert client.post("/api/sequences", json=sequence).status_code == 201
    macro = {"name": "Pose", "project_id": ids["project"], "data": {"code": "x = 'nuit.wav'"}}
    assert client.post("/api/entities/macro", json=macro).status_code == 201

    answer = client.get(f"/api/projects/{ids['project']}/export")
    warnings = json.loads(__import__("urllib.parse").parse.unquote(answer.headers["x-export-warnings"]))
    with zipfile.ZipFile(io.BytesIO(answer.content)) as zf:
        assert sorted(n for n in zf.namelist() if n.startswith("audio/")) == sorted(f"audio/{n}" for n in named)
    [renamed] = [w for w in warnings if "script gardera l'ancien nom" in w]
    assert "« acte 1/pluie.wav »" in renamed and "son.mp3" not in renamed and "absent" not in renamed
    assert any("par son chemin complet : non exporté" in w for w in warnings)

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path / "cible")
    assert _import(client, answer.content).status_code == 201
    assert (tmp_path / "cible" / "acte 1" / "pluie.wav").read_bytes() == b"acte 1/pluie.wav"

    # Rien de renommé, rien à dire ; un autre contenu sous le même nom, et l'import nomme chaque script.
    assert not [w for w in _import(client, answer.content).json()["warnings"] if "écrit encore" in w]
    for name in named:
        (tmp_path / "cible" / name).write_bytes(b"autre")
    told = [w for w in _import(client, answer.content).json()["warnings"] if "écrit encore" in w]
    assert len(told) == 4 and not any("son.mp3" in w for w in told)  # son.mp3 : un bloc, qui suit
    for name, where in {
        "l'orage.wav": f"vue « {view['name']} » → script de démarrage",
        "acte 1/pluie.wav": f"vue « {view['name']} » → pad (#",
        "vent.wav": "→ Orage",
        "nuit.wav": "→ Pose",
    }.items():
        [line] = [w for w in told if f"« {name} » au lieu de « {name[:-4]}-" in w]
        assert where in line


def test_export_warns_about_a_missing_sound_and_import_rejects_bad_archives(client, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)  # son.mp3 n'y est pas
    ids = _build_project(client)
    resp = client.get(f"/api/projects/{ids['project']}/export")
    assert "introuvable" in json.loads(__import__("urllib.parse").parse.unquote(resp.headers["x-export-warnings"]))[0]

    assert _import(client, b"pas un zip").status_code == 422
    empty = io.BytesIO()
    with zipfile.ZipFile(empty, "w") as zf:
        zf.writestr("autre.txt", "x")
    assert _import(client, empty.getvalue()).status_code == 422

    def archive(payload: dict, extra: dict | None = None) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("project.json", json.dumps(payload))
            for name, content in (extra or {}).items():
                zf.writestr(name, content)
        return buf.getvalue()

    base = {"format": "padloom2-project", "exported_at": "x", "project": {"name": "X"}}
    assert _import(client, archive({**base, "format_version": 99})).status_code == 422
    evil = _import(client, archive({**base, "audio": ["../evil.mp3"]}, {"audio/../evil.mp3": "x"}))
    assert evil.status_code == 422 and not (tmp_path.parent / "evil.mp3").exists()
    # Archive incohérente : rien ne doit rester en base. `kind` de Device étant une chaîne
    # libre depuis R3, on prend un champ réellement mal typé plutôt qu'un kind inconnu.
    before = len(client.get("/api/projects").json())
    broken = archive({**base, "format_version": FORMAT_VERSION, "devices": [{"id": "pas-un-entier", "name": "d", "kind": "midi"}]})
    assert _import(client, broken).status_code == 422
    assert len(client.get("/api/projects").json()) == before


def test_import_and_port_change_start_listening_on_midi_devices(client, monkeypatch, tmp_path):
    """Sans ça, un contrôleur importé (ou dont on change le port) resterait sourd jusqu'au redémarrage."""
    from packs.midi import dispatch as midi_dispatch

    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(midi, "list_device_ports", lambda: [])
    calls = []
    monkeypatch.setattr(midi_dispatch, "resume_listening", lambda: calls.append(1))
    ids = _build_project(client)
    data = client.get(f"/api/projects/{ids['project']}/export").content
    calls.clear()  # la création du périphérique de départ déclenche déjà l'écoute

    body = _import(client, data).json()
    assert len(calls) == 1
    midi_device = next(p for p in body["ports"] if p["kind"] == "midi")
    client.patch(f"/api/devices/{midi_device['device_id']}", json={"config": {"port_name": "Autre"}})
    assert len(calls) == 2


SPOT = '''
BLOCK = {
    "kind": "spot",
    "label": "Spot",
    "category": "Perso",
    "fields": [{"key": "device_id", "label": "Device", "type": "ref", "entity": "device", "default": None}],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    return "default"
'''


def test_custom_blocks_travel_as_an_offer_never_installed_without_confirmation(client, library_dir):
    from blocks import library

    (library_dir / "spot.py").write_text(SPOT)
    library.reload()
    pid = _post(client, "/api/projects", {"name": "Perso"})["id"]
    _post(client, "/api/devices", {"name": "Décalage", "kind": "dmx_artnet", "config": {"host": "1.1.1.1"}, "project_id": 1})
    device = _post(client, "/api/devices", {"name": "Face", "kind": "dmx_artnet", "config": {"host": "2.2.2.2"}, "project_id": pid})
    view = _post(client, "/api/views", {"name": "V", "project_id": pid})
    widget = _post(client, "/api/widgets", {"view_id": view["id"], "kind": "pad", "layout": {"col": 0, "row": 0}, "style": {}})
    graph = {"nodes": [{"id": "t", "type": "trigger", "data": {}}, {"id": "s", "type": "spot", "data": {"device_id": device["id"]}}], "edges": []}
    client.put(f"/api/widgets/{widget['id']}/block-flow", json={"graph_data": graph})
    data = client.get(f"/api/projects/{pid}/export").content
    assert json.loads(zipfile.ZipFile(io.BytesIO(data)).read("project.json"))["blocks"] == [{"kind": "spot", "source": SPOT}]

    (library_dir / "spot.py").unlink()  # « l'autre ordinateur » n'a pas ce bloc
    library.reload()
    body = _import(client, data).json()

    assert body["blocks"] == [{"kind": "spot", "status": "missing", "source": SPOT}]
    assert library.get_meta("spot") is None and not (library_dir / "spot.py").exists()  # rien d'installé
    assert not any("absent" in w for w in body["warnings"])
    [new_device] = [d for d in client.get(f"/api/devices?project_id={body['project_id']}").json()]
    [new_view] = client.get(f"/api/views?project_id={body['project_id']}").json()
    [new_widget] = client.get(f"/api/views/{new_view['id']}").json()["widgets"]
    nodes = client.get(f"/api/widgets/{new_widget['id']}/block-flow").json()["graph_data"]["nodes"]
    assert nodes[1]["data"]["device_id"] == new_device["id"] != device["id"]  # champs lus sans exécuter le code

    assert client.post("/api/block-library", json={"kind": "spot", "source": SPOT}).status_code == 201  # confirmation
    assert _import(client, data).json()["blocks"] == [{"kind": "spot", "status": "identical", "source": None}]

    (library_dir / "spot.py").write_text(SPOT + "\n# modifié ici\n")
    library.reload()
    again = _import(client, data).json()
    assert again["blocks"][0]["status"] == "different" and any("version différente" in w for w in again["warnings"])
    assert "modifié ici" in (library_dir / "spot.py").read_text()  # jamais écrasé


def test_installed_package_exports_only_the_editor_folder(tmp_path, monkeypatch):
    """Paquet installé, pas de git : un bloc perso est ce qui est dans le dossier de l'éditeur,
    y compris une version modifiée d'un bloc de pack. Les blocs fournis ne partent pas."""
    import pack_loader
    from blocks import library
    from services import project_export

    monkeypatch.setattr(library, "INSTALLED", True)
    monkeypatch.setattr(library, "DEFAULT_PACK_DIR", tmp_path)
    original = pack_loader.PACKS_DIR / "dmx" / "blocks" / "assign_scene.py"
    try:
        (tmp_path / "assign_scene.py").write_text(original.read_text() + "\n# modifié\n")
        (tmp_path / "spot.py").write_text(SPOT)
        library.reload()
        found = project_export._custom_blocks({"assign_scene", "spot", "condition"}, [])
        assert [b.kind for b in found] == ["assign_scene", "spot"]
    finally:
        monkeypatch.undo()
        library.reload()
