"""Pack `projection` : la bibliothèque d'images et de vidéos, et ce que reçoivent les écrans."""

import asyncio
import io
import json
import os
import time

import pytest

import extensions
from services import project_import
from packs.projection import files, screen, surtitles

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40
MP4 = b"\x00\x00\x00\x20ftypisom" + bytes(range(256)) * 4
WEBM = b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm" + b"\x00" * 80


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setitem(extensions._file_stores, files.STORE, lambda: tmp_path)
    monkeypatch.setattr(screen, "_fond", None)
    monkeypatch.setattr(surtitles, "_lists", {})
    monkeypatch.setattr(surtitles, "_current", None)
    monkeypatch.setattr(surtitles, "_visible", False)
    monkeypatch.setattr(surtitles, "_asked", False)
    return tmp_path


def _upload(client, name: str, content: bytes):
    return client.post("/api/projection/images", files={"file": (name, content)})


def _upload_video(client, name: str, content: bytes):
    return client.post("/api/projection/videos", params={"name": name}, content=content)


def _pad(client, *blocks: tuple[str, dict]) -> int:
    """Un pad dont chaque bloc est branché sur le déclencheur."""
    view = client.post("/api/views", json={"name": "Régie"}).json()["id"]
    widget = client.post("/api/widgets", json={"view_id": view, "kind": "pad"}).json()["id"]
    nodes = [{"id": "t", "type": "trigger"}] + [
        {"id": f"b{i}", "type": kind, "data": data} for i, (kind, data) in enumerate(blocks)
    ]
    edges = [{"id": f"e{i}", "source": "t", "target": f"b{i}"} for i in range(len(blocks))]
    client.put(f"/api/widgets/{widget}/block-flow", json={"graph_data": {"nodes": nodes, "edges": edges}})
    return widget


def _press(client, widget: int) -> dict:
    return client.post(f"/api/widgets/{widget}/trigger", json={"context": {}}).json()


def test_the_type_comes_from_the_content_not_from_the_name(client, store):
    saved = _upload(client, "affiche.html", JPEG)
    assert saved.status_code == 201
    assert saved.json()["id"] == "projection/affiche.jpg"
    served = client.get(saved.json()["url"])
    assert served.content == JPEG
    assert served.headers["content-type"] == "image/jpeg"
    assert served.headers["x-content-type-options"] == "nosniff"

    for name, content in (("x.png", b"<html>"), ("logo.svg", b"<svg onload='alert(1)'/>"), ("vide.jpg", b"")):
        assert _upload(client, name, content).status_code == 415
    # Un fichier posé là autrement (import d'un projet, à la main) passe par la même vérification.
    (store / "projection" / "piege.svg").write_bytes(b"<svg/>")
    assert client.get("/api/projection/images/piege.svg").status_code == 404
    assert [i["name"] for i in client.get("/api/projection/images").json()] == ["affiche.jpg"]


def test_an_image_too_heavy_is_refused(client, monkeypatch, store):
    monkeypatch.setattr(files, "MAX_BYTES", len(PNG) - 1)
    assert _upload(client, "x.png", PNG).status_code == 413
    assert not (store / "projection").exists()


@pytest.mark.parametrize(
    ("name", "stored"),
    [
        ("../../etc/passwd.png", "passwd.png"),
        ("C:\\photos\\Été.png", "Été.png"),
        (".cache.png", "cache.png"),
        ("...", "image.png"),
        ("a" * 300 + ".png", "a" * 80 + ".png"),
    ],
)
def test_names_are_safe(store, name, stored):
    assert files.save_image(name, PNG)["name"] == stored
    assert (store / "projection" / stored).is_file()


def test_no_image_ever_replaces_another(store):
    assert files.save_image("a.png", PNG)["name"] == "a.png"
    assert files.save_image("a.png", PNG)["name"] == "a.png"  # la même : pas de doublon
    assert files.save_image("a.png", PNG + b"1")["name"] == "a_2.png"
    assert (store / "projection" / "a.png").read_bytes() == PNG


def test_nothing_outside_the_folder_is_reachable(client, store):
    files.save_image("a.png", PNG)
    (store / "secret.png").write_bytes(PNG)
    (store / "projection" / "lien.png").symlink_to(store / "secret.png")
    for ref in ("../secret.png", "projection/../../secret.png", str(store / "secret.png"), "lien.png", "", "."):
        with pytest.raises(files.FileMissing):
            files.find(ref, files.IMAGE)
    assert client.get("/api/projection/images/..%2Fsecret.png").status_code == 404
    assert client.delete("/api/projection/images/lien.png").status_code == 404
    assert (store / "secret.png").exists()


def test_a_screen_gets_the_state_on_opening_then_each_change(client):
    image = _upload(client, "a.png", PNG).json()
    show = _pad(client, ("project_image", {"image": image["id"], "fade": 2}))
    black = _pad(client, ("project_black", {"fade": 0}))
    with client.websocket_connect("/ws/projection") as first:
        assert first.receive_json() == {"fond": None, "surtitre": None}  # rien demandé : la page garde ce qu'elle montre
        _press(client, show)
        assert first.receive_json()["fond"] == {"image": image["url"], "fondu": 2}
        with client.websocket_connect("/ws/projection") as reloaded:
            assert reloaded.receive_json()["fond"]["image"] == image["url"]
        _press(client, black)
        assert first.receive_json()["fond"] == {"image": None, "fondu": 0}


def test_a_quiet_link_still_beats(client, monkeypatch):
    monkeypatch.setattr(screen, "BEAT", 0.05)
    with client.websocket_connect("/ws/projection") as ws:
        started = time.monotonic()
        assert [ws.receive_json() for _ in range(3)] == [{"fond": None, "surtitre": None}] * 3
        assert time.monotonic() - started < 2


def test_a_missing_image_is_an_error_and_leaves_the_screen_alone(client):
    image = _upload(client, "a.png", PNG).json()
    _press(client, _pad(client, ("project_image", {"image": image["id"], "fade": 0})))
    before = screen.state()
    gone = _upload(client, "b.png", PNG + b"1").json()
    assert client.delete("/api/projection/images/b.png").status_code == 204
    for ref in (gone["id"], None):
        log = _press(client, _pad(client, ("project_image", {"image": ref})))
        assert log["context"]["projection_error"]
        assert screen.state() == before


def test_panic_goes_black(client):
    image = _upload(client, "a.png", PNG).json()
    _press(client, _pad(client, ("project_image", {"image": image["id"], "fade": 5})))
    _press(client, _pad(client, ("panic", {})))
    assert screen.state() == {"fond": {"image": None, "fondu": 0}}


def test_images_travel_with_the_project(client, store, tmp_path_factory, monkeypatch):
    image = _upload(client, "a.png", PNG).json()
    _pad(client, ("project_image", {"image": image["id"], "fade": 1}))
    archive = client.get("/api/projects/1/export").content

    # L'autre machine a déjà une autre image de ce nom : la sienne reste, le bloc suit la nouvelle.
    other = tmp_path_factory.mktemp("autre")
    monkeypatch.setitem(extensions._file_stores, files.STORE, lambda: other)
    files.save_image("a.png", PNG + b"autre")
    imported = client.post("/api/projects/import", files={"file": ("p.zip", io.BytesIO(archive))})
    assert imported.status_code in (200, 201), imported.text
    pid = imported.json()["project_id"]
    view = client.get(f"/api/views?project_id={pid}").json()[0]["id"]
    widget = client.get(f"/api/widgets?view_id={view}").json()[0]["id"]
    graph = client.get(f"/api/widgets/{widget}/block-flow").json()["graph_data"]
    ref = next(n["data"]["image"] for n in graph["nodes"] if n["type"] == "project_image")
    assert ref != image["id"]
    assert files.find(ref, files.IMAGE)[0].read_bytes() == PNG
    assert (other / "projection" / "a.png").read_bytes() == PNG + b"autre"


def test_block_menus_never_mix_images_and_videos(client):
    _upload(client, "a.png", PNG)
    _upload_video(client, "b.mp4", MP4)
    assert client.get("/api/entities/files?project_id=1").json() == [
        {"id": "projection/a.png", "name": "a.png", "media": "image"},
        {"id": "projection/b.mp4", "name": "b.mp4", "media": "video"},
    ]
    filters = {
        b["kind"]: b["fields"][0]["filter"]
        for b in client.get("/api/block-library").json()["blocks"]
        if b["kind"].startswith("project_") and b["kind"] not in ("project_black", "project_camera")
    }
    assert filters.pop("project_image") == {"media": ["image"]}
    assert filters == dict.fromkeys(
        ("project_video", "project_video_loop", "project_video_black"), {"media": ["video"]}
    )
    # Une vidéo désignée comme image (bloc collé, script) est refusée, et l'inverse aussi.
    assert client.get("/api/projection/images/b.mp4").status_code == 404
    assert client.get("/api/projection/videos/a.png").status_code == 404


# --- Vidéos ---


def test_a_video_type_comes_from_its_content(client, store):
    for name, content, stored in (
        ("Ciel d'été.avi", MP4, "Ciel d_été.mp4"),
        ("../clip", WEBM, "clip.webm"),
        ("tel.MOV", MP4.replace(b"isom", b"qt  "), "tel.mov"),
    ):
        saved = _upload_video(client, name, content)
        assert (saved.status_code, saved.json()["name"]) == (201, stored)
        assert client.get(saved.json()["url"]).content == content
    mkv, heic, m4a = WEBM.replace(b"webm", b"matr"), MP4.replace(b"isom", b"heic"), MP4.replace(b"isom", b"M4A ")
    for content in (mkv, heic, m4a, PNG, b"<html>" * 50, b""):
        assert _upload_video(client, "x.mp4", content).status_code == 415
    # Rien des fichiers refusés, pas même un morceau.
    assert sorted(os.listdir(store / "projection")) == ["Ciel d_été.mp4", "clip.webm", "tel.mov"]


def test_a_video_never_replaces_another(client):
    assert _upload_video(client, "a.mp4", MP4).json()["name"] == "a.mp4"
    assert _upload_video(client, "a.mp4", MP4).json()["name"] == "a.mp4"
    assert _upload_video(client, "a.mp4", MP4 + b"1").json()["name"] == "a_2.mp4"


def test_a_video_too_heavy_is_refused_announced_or_not(client, monkeypatch, store):
    monkeypatch.setattr(files, "MAX_VIDEO_BYTES", len(MP4) - 1)
    assert _upload_video(client, "a.mp4", MP4).status_code == 413
    assert _upload_video(client, "a.mp4", iter([MP4[:500], MP4[500:]])).status_code == 413
    assert os.listdir(store / "projection") == []


def test_an_interrupted_import_leaves_nothing(store):
    seen = []

    async def cut():
        yield MP4
        seen.extend(files.list_files())  # un import en cours n'est pas dans la bibliothèque
        seen.append(os.listdir(store / "projection"))
        raise ConnectionError

    with pytest.raises(ConnectionError):
        asyncio.run(files.save_video("a.mp4", cut()))
    assert len(seen) == 1 and seen[0][0].endswith(".part")
    assert os.listdir(store / "projection") == []


def test_a_part_left_by_a_crash_is_swept_but_not_one_being_written(client, store):
    (store / "projection").mkdir()
    old, recent = store / "projection" / ".old.part", store / "projection" / ".recent.part"
    old.write_bytes(MP4)
    recent.write_bytes(MP4)
    os.utime(old, (0, 0))
    _upload_video(client, "a.mp4", MP4)
    assert not old.exists() and recent.exists()
    assert client.get("/api/projection/videos/.recent.part").status_code == 404


def test_a_video_is_read_by_ranges(client):
    url = _upload_video(client, "a.mp4", MP4).json()["url"]
    part = client.get(url, headers={"Range": "bytes=100-199"})
    assert part.status_code == 206
    assert part.content == MP4[100:200]
    assert part.headers["content-range"] == f"bytes 100-199/{len(MP4)}"
    assert part.headers["content-type"] == "video/mp4"
    assert client.get(url, headers={"Range": f"bytes={len(MP4)}-"}).status_code == 416


@pytest.mark.parametrize(
    ("kind", "end"), [("project_video", "garde"), ("project_video_loop", "boucle"), ("project_video_black", "noir")]
)
def test_a_video_block_sends_the_video_and_since_when(client, monkeypatch, kind, end):
    video = _upload_video(client, "a.mp4", MP4).json()
    pad = _pad(client, (kind, {"video": video["id"], "fade": 2}))
    _press(client, pad)
    first = screen.state()["fond"]
    assert first["depuis"] < 1
    assert first == first | {"video": video["url"], "fin": end, "fondu": 2}

    later = time.monotonic() + 40
    monkeypatch.setattr(screen.time, "monotonic", lambda: later)
    again = screen.state()["fond"]
    assert again["geste"] == first["geste"]  # un rappel n'est pas un nouveau geste
    assert 39 < again["depuis"] < 41
    _press(client, pad)  # le même pad : elle repart
    assert screen.state()["fond"]["geste"] != first["geste"]
    assert screen.state()["fond"]["depuis"] == 0


def test_a_missing_video_or_an_image_in_its_place_leaves_the_screen_alone(client):
    image = _upload(client, "a.png", PNG).json()
    for ref in ("projection/absente.mp4", image["id"], None):
        log = _press(client, _pad(client, ("project_video", {"video": ref})))
        assert log["context"]["projection_error"]
        assert screen.state() == {"fond": None}


def test_panic_cuts_a_video(client):
    video = _upload_video(client, "a.mp4", MP4).json()
    _press(client, _pad(client, ("project_video_loop", {"video": video["id"], "fade": 5})))
    _press(client, _pad(client, ("panic", {})))
    assert screen.state() == {"fond": {"image": None, "fondu": 0}}


def test_the_booth_knows_what_each_screen_manages_to_do(client, monkeypatch):
    def booth():
        return client.get("/api/projection/ecrans").json()

    def settled(count):  # le rapport arrive par une autre connexion
        for _ in range(100):
            if len(booth()["ecrans"]) == count:
                break
            time.sleep(0.01)
        return booth()

    assert booth() == {"projete": None, "ecrans": []}
    video = _upload_video(client, "Ciel été.mp4", MP4).json()
    _press(client, _pad(client, ("project_video", {"video": video["id"]})))
    with client.websocket_connect("/ws/projection") as ws:
        ws.receive_json()
        for junk in ("", "[]", '{"etat": "<b>", "son": true}', '{"etat": ["ok"], "son": true}', '{"etat": "ok"}'):
            ws.send_text(junk)
        ws.send_json({"etat": "illisible", "son": False})
        assert settled(1) == {"projete": "Ciel été.mp4", "ecrans": [{"etat": "illisible", "son": False, "camera": None, "reglage": False}]}
        # Un écran muet depuis trop longtemps ne compte plus.
        real = time.monotonic
        monkeypatch.setattr(screen.time, "monotonic", lambda: real() + 3 * screen.BEAT)
        assert booth()["ecrans"] == []
    _press(client, _pad(client, ("project_black", {})))
    assert booth()["projete"] == "noir"


def test_a_project_too_heavy_to_import_without_its_video_finds_it_again_by_name(client, store, monkeypatch, tmp_path_factory):
    """Ce que dit le guide quand la vidéo dépasse la limite d'import."""
    video = _upload_video(client, "a.mp4", MP4).json()
    _pad(client, ("project_video", {"video": video["id"]}))
    archive = client.get("/api/projects/1/export").content
    with monkeypatch.context() as small:
        small.setattr(project_import, "_MAX_ARCHIVE_BYTES", len(MP4))
        refused = client.post("/api/projects/import", files={"file": ("p.zip", io.BytesIO(archive))})
        assert refused.status_code == 422 and "volumineuse" in refused.json()["detail"]
    client.delete("/api/projection/videos/a.mp4")
    light = client.get("/api/projects/1/export")
    assert "a.mp4" in light.headers["x-export-warnings"]

    other = tmp_path_factory.mktemp("autre")
    monkeypatch.setitem(extensions._file_stores, files.STORE, lambda: other)
    imported = client.post("/api/projects/import", files={"file": ("p.zip", io.BytesIO(light.content))}).json()
    _upload_video(client, "a.mp4", MP4)
    view = client.get(f"/api/views?project_id={imported['project_id']}").json()[0]["id"]
    widget = client.get(f"/api/widgets?view_id={view}").json()[0]["id"]
    _press(client, widget)
    assert screen.state()["fond"]["video"].startswith("/api/projection/videos/a.mp4")


# --- Caméra et réglage de l'écran ---


def test_the_camera_block_asks_every_screen_for_its_own_camera(client):
    _press(client, _pad(client, ("project_camera", {"fade": 2})))
    assert screen.state() == {"fond": {"camera": True, "fondu": 2}}
    assert client.get("/api/projection/ecrans").json()["projete"] == "camera"
    _press(client, _pad(client, ("panic", {})))
    assert screen.state() == {"fond": {"image": None, "fondu": 0}}


def test_the_booth_learns_why_the_camera_is_missing_and_that_the_test_card_is_up():
    def read(**more):
        return screen._read_report(json.dumps({"etat": "ok", "son": True, **more}))

    # Une page ouverte avant la mise à jour ne dit rien de la caméra ni du réglage.
    assert read() == {"etat": "ok", "son": True, "camera": None, "reglage": False}
    assert read(camera="refusee", reglage=True) == {"etat": "ok", "son": True, "camera": "refusee", "reglage": True}
    for junk in ("<b>", ["http"], {"a": 1}, 3):
        assert read(camera=junk, reglage=junk) == read()
    assert screen._read_report("[]") is None
