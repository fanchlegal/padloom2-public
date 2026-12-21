"""Le spectacle d'un projet : état courant, versions, rendus, et l'aller-retour par l'export
d'un projet (SIMU-04)."""

import io
import zipfile

S = "/api/simu/projets"


def _project(client, name: str = "Rhinocéros") -> int:
    resp = client.post("/api/projects", json={"name": name})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_each_project_has_its_own_show_created_on_first_open(client):
    a, b = _project(client, "Rhinocéros"), _project(client, "Ubu")
    show_a = client.get(f"{S}/{a}").json()
    # Un spectacle neuf est vide : ni lumière, ni élément, une mémoire à remplir.
    assert show_a["nom"] == "Rhinocéros" and [c["n"] for c in show_a["cues"]] == ["Mémoire 1"]
    assert (show_a["fx"], show_a["gu"], show_a["it"]) == ([], [], [])
    show_a["cues"][0]["lv"]["3"] = 12.5
    assert client.put(f"{S}/{a}", json=show_a).status_code == 200
    assert client.get(f"{S}/{a}").json() == show_a
    assert client.get(f"{S}/{b}").json()["nom"] == "Ubu"
    assert client.get(f"{S}/999").status_code == 404


def test_invalid_show_is_refused_and_left_untouched(client):
    pid = _project(client)
    show = client.get(f"{S}/{pid}").json()
    bad = client.put(f"{S}/{pid}", json={**show, "sol": "herbe"})
    assert bad.status_code == 422 and "sol" in bad.json()["detail"]
    assert client.get(f"{S}/{pid}").json() == show


def test_versions_are_named_listed_and_restored(client):
    pid = _project(client)
    show = client.get(f"{S}/{pid}").json()
    vid = client.post(f"{S}/{pid}/versions", json={"nom": "Pour la lecture / mardi"}).json()["id"]
    client.put(f"{S}/{pid}", json={**show, "nom": "Changé"})
    versions = client.get(f"{S}/{pid}/versions").json()
    assert versions[0]["id"] == vid and versions[0]["nom"] == "Pour la lecture mardi"

    restored = client.post(f"{S}/{pid}/versions/{vid}/restaurer").json()
    assert restored["nom"] == "Rhinocéros" == client.get(f"{S}/{pid}").json()["nom"]
    kept = [v for v in client.get(f"{S}/{pid}/versions").json() if v["nom"].startswith("avant retour")]
    assert len(kept) == 1
    assert client.post(f"{S}/{pid}/versions/inconnue/restaurer").status_code == 404


def test_version_is_renamed_and_keeps_its_name_through_export(client):
    pid = _project(client)
    vid = client.post(f"{S}/{pid}/versions", json={"nom": "envoi"}).json()["id"]
    client.post(f"{S}/{pid}/rendus?nom=a.png", content=b"png")  # rattachée à cette version
    resp = client.patch(f"{S}/{pid}/versions/{vid}", json={"nom": "Lecture / mardi"})
    assert resp.status_code == 200 and resp.json() == {"id": vid, "nom": "Lecture mardi"}
    [v] = client.get(f"{S}/{pid}/versions").json()
    assert v["nom"] == "Lecture mardi" and v["rendus"] == [f"{vid} a.png"]
    assert client.patch(f"{S}/{pid}/versions/inconnue", json={"nom": "x"}).status_code == 404

    exported = client.get(f"/api/projects/{pid}/export").content
    new = client.post("/api/projects/import", files={"file": ("p.zip", exported, "application/zip")}).json()
    [copy] = client.get(f"{S}/{new['project_id']}/versions").json()
    assert copy["id"] == vid and copy["nom"] == "Lecture mardi"


def test_render_is_attached_to_the_version_of_the_saved_state(client):
    pid = _project(client)
    show = client.get(f"{S}/{pid}").json()
    first = client.post(f"{S}/{pid}/rendus?nom=rhinoceros.pdf", content=b"%PDF-1.4").json()
    again = client.post(f"{S}/{pid}/rendus?nom=tableau-1.png", content=b"png").json()
    assert first["version"] == again["version"]  # rien n'a changé entre les deux envois
    client.put(f"{S}/{pid}", json={**show, "nom": "Autre"})
    third = client.post(f"{S}/{pid}/rendus?nom=rhinoceros.pdf", content=b"%PDF-1.4").json()
    assert third["version"] != first["version"]
    by_version = {v["id"]: v["rendus"] for v in client.get(f"{S}/{pid}/versions").json()}
    assert len(by_version[first["version"]]) == 2
    got = client.get(f"{S}/{pid}/rendus/{third['fichier']}")
    assert got.content == b"%PDF-1.4" and got.headers["content-type"] == "application/pdf"
    assert client.post(f"{S}/{pid}/rendus?nom=x.sh", content=b"").status_code == 422
    assert client.get(f"{S}/{pid}/rendus/absent.png").status_code == 404


def test_entity_listing_never_carries_the_images(client):
    pid = _project(client)
    client.post(f"{S}/{pid}/rendus?nom=a.png", content=b"x" * 1000)
    [row] = client.get(f"/api/entities/simu_render?project_id={pid}").json()
    assert set(row) == {"id", "name"}


def test_show_travels_with_the_project_export(client):
    """Un projet exporté puis importé sous un autre nom rouvre son simulateur à l'identique :
    état courant, versions et images."""
    pid = _project(client, "Rhinocéros")
    client.get(f"{S}/{pid}")  # créé à la première ouverture
    show = {**client.get("/api/simu/exemple").json(), "nom": "Rhinocéros"}
    show["cues"][1]["txt"] = "Une ombre « longue »"
    client.put(f"{S}/{pid}", json=show)
    sent = client.post(f"{S}/{pid}/rendus?nom=rhinoceros.pdf", content=b"%PDF-1.4 \x00\xff").json()
    versions = client.get(f"{S}/{pid}/versions").json()

    exported = client.get(f"/api/projects/{pid}/export")
    assert exported.status_code == 200
    assert zipfile.ZipFile(io.BytesIO(exported.content)).namelist() == ["project.json"]
    imported = client.post("/api/projects/import", files={"file": ("p.zip", exported.content, "application/zip")})
    assert imported.status_code == 201, imported.text
    new = imported.json()["project_id"]
    assert new != pid and imported.json()["name"] != "Rhinocéros"

    assert client.get(f"{S}/{new}").json() == show
    assert client.get(f"{S}/{new}/versions").json() == versions
    assert client.get(f"{S}/{new}/rendus/{sent['fichier']}").content == b"%PDF-1.4 \x00\xff"
    # deux projets, deux spectacles : retoucher la copie ne touche pas l'original
    client.put(f"{S}/{new}", json={**show, "haze": 5})
    assert client.get(f"{S}/{pid}").json() == show


def test_reference_image_per_cue_is_the_last_one_kept(client):
    pid = _project(client)
    assert client.get(f"{S}/{pid}/references").json() == {}
    one = client.post(f"{S}/{pid}/rendus?nom=t1-reference.jpg&tableau=t1", content=b"un").json()
    two = client.post(f"{S}/{pid}/rendus?nom=t1-reference.jpg&tableau=t1", content=b"deux").json()
    client.post(f"{S}/{pid}/rendus?nom=autre.png", content=b"png")
    assert one["fichier"] != two["fichier"]  # même nom, même version : le second ne masque pas le premier
    refs = client.get(f"{S}/{pid}/references").json()
    assert refs == {"t1": two["fichier"]}
    assert client.get(f"{S}/{pid}/rendus/{refs['t1']}").content == b"deux"
    assert client.get(f"{S}/{pid}/rendus/{one['fichier']}").content == b"un"
