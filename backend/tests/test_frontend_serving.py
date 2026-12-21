import main


def test_player_manifest_starts_on_the_player(client):
    r = client.get("/player/3/manifest.json")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/manifest+json"
    body = r.json()
    assert body["start_url"] == "/player/3"
    assert body["id"] == "/player/3"
    assert body["scope"] == "/"


def test_deep_links_get_the_spa_and_api_stays_json(client):
    if not main.FRONTEND_BUILD.is_dir():  # route montée seulement si le build existe
        return
    for url in ("/player/3", "/p/hue-lights", "/"):
        r = client.get(url)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"], url
    assert client.get("/manifest.json").json()["start_url"] == "/"
    assert client.get("/api/nope").status_code == 404
    # Jamais un fichier hors du build : on reçoit index.html, pas main.py.
    assert "FRONTEND_BUILD" not in client.get("/..%2F..%2Fbackend%2Fmain.py").text
