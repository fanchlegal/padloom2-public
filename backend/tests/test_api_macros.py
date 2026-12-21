"""Lancer une macro depuis l'interface : ce qui revient à l'écran quand elle marche, et quand
elle échoue au milieu de 180 widgets.

Le CRUD n'est pas retesté ici : une macro est une `Entity(kind="macro")` et passe par
`/api/entities`, déjà couvert par `test_api_entities.py`.
"""


def create_macro(client, code: str, name: str = "Poser la vue") -> int:
    response = client.post(
        "/api/entities/macro", json={"name": name, "project_id": 1, "data": {"code": code}}
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


def test_a_macro_builds_a_view_and_reports_what_it_did(client):
    macro_id = create_macro(
        client,
        """
vue = pl.create_view("Show", cols=2, rows=2, replace=True)
for col in range(2):
    pad = pl.create_widget(vue, "pad", {"label": f"GO {col}"}, col=col, row=0)
    pl.set_flow(pad, [("panic", {})])
print(f"{len(vue.widgets())} pads posés")
""",
    )

    result = client.post(f"/api/macros/{macro_id}/run").json()
    assert result == {"ok": True, "output": "2 pads posés\n", "error": None}

    views = client.get("/api/views?project_id=1").json()
    view = next(v for v in views if v["name"] == "Show")
    widgets = client.get(f"/api/widgets?view_id={view['id']}").json()
    assert sorted(w["style"]["label"] for w in widgets) == ["GO 0", "GO 1"]


def test_a_macro_is_replayable(client):
    macro_id = create_macro(client, 'pl.create_widget(pl.create_view("Show", replace=True), "pad")')

    for _ in range(3):
        assert client.post(f"/api/macros/{macro_id}/run").json()["ok"] is True

    shows = [v for v in client.get("/api/views?project_id=1").json() if v["name"] == "Show"]
    assert len(shows) == 1
    assert len(client.get(f"/api/widgets?view_id={shows[0]['id']}").json()) == 1


def test_a_failing_macro_reports_the_line_and_keeps_what_was_committed(client):
    macro_id = create_macro(
        client,
        """
vue = pl.create_view("Show", replace=True)
print("vue posée")
pl.create_widget(vue, "pad", {}, col=0, row=0)
raise ValueError("pas de projecteur")
""",
    )

    result = client.post(f"/api/macros/{macro_id}/run").json()
    assert result["ok"] is False
    # La ligne du script, pas celle du noyau — sinon « ça n'a pas marché » et débrouille-toi.
    assert result["error"] == "ValueError (ligne 5) : pas de projecteur"
    assert result["output"] == "vue posée\n"
    # Une macro n'est pas une transaction : ce qui était commité avant l'erreur reste.
    shows = [v for v in client.get("/api/views?project_id=1").json() if v["name"] == "Show"]
    assert len(shows) == 1


def test_a_syntax_error_comes_back_with_its_line_too(client):
    """La ligne que Python désigne — ici celle de la parenthèse restée ouverte, pas celle où il
    s'en aperçoit — et son message seul : le fichier et la ligne sont déjà en tête."""
    macro_id = create_macro(client, "vue = pl.create_view(\nif")
    result = client.post(f"/api/macros/{macro_id}/run").json()
    assert result["ok"] is False
    assert result["error"] == "SyntaxError (ligne 1) : \'(\' was never closed"


def test_a_macro_writes_in_its_own_project(client):
    client.post("/api/projects", json={"name": "Autre"})
    projects = client.get("/api/projects").json()
    other = next(p for p in projects if p["name"] == "Autre")

    response = client.post(
        "/api/entities/macro",
        json={"name": "Ailleurs", "project_id": other["id"], "data": {"code": 'pl.create_view("Là-bas")'}},
    )
    macro_id = response.json()["id"]

    assert client.post(f"/api/macros/{macro_id}/run").json()["ok"] is True
    names = [v["name"] for v in client.get(f"/api/views?project_id={other['id']}").json()]
    assert "Là-bas" in names
    assert "Là-bas" not in [v["name"] for v in client.get("/api/views?project_id=1").json()]


def test_an_unknown_macro_is_a_404(client):
    assert client.post("/api/macros/4242/run").status_code == 404


def test_a_run_tells_the_open_screens_which_views_changed(client, monkeypatch):
    """Sans ça, une vue affichée à l'écran reste celle d'avant la macro et on se demande
    pourquoi « il ne s'est rien passé »."""
    import live

    sent: list[dict] = []

    async def capture(message: dict) -> None:
        sent.append(message)

    monkeypatch.setattr(live, "broadcast", capture)

    macro_id = create_macro(
        client,
        'vue = pl.create_view("Show", replace=True)\npl.create_widget(vue, "pad", {}, col=0, row=0)',
    )
    client.post(f"/api/macros/{macro_id}/run")

    reloads = [m for m in sent if m["type"] == "view_reload"]
    assert len(reloads) == 1
    view = next(v for v in client.get("/api/views?project_id=1").json() if v["name"] == "Show")
    assert reloads[0]["view_ids"] == [view["id"]]


def test_a_macro_that_changes_nothing_says_nothing(client, monkeypatch):
    import live

    sent: list[dict] = []
    monkeypatch.setattr(live, "broadcast", lambda message: sent.append(message))

    macro_id = create_macro(client, 'print("je ne touche à rien")')
    assert client.post(f"/api/macros/{macro_id}/run").json()["ok"] is True
    assert sent == []


def test_a_macro_can_be_split_into_functions(client):
    """BUG-061 : `pl` et `ctx` passés en locals, une fonction définie dans le script ne les
    voyait pas. Une macro de 300 lignes ne s'écrit pas au niveau supérieur."""
    macro_id = create_macro(
        client,
        """
def pose(nom):
    return pl.create_view(nom, replace=True, cols=int(ctx["project_id"]))

print(pose("Show").name)
""",
    )
    assert client.post(f"/api/macros/{macro_id}/run").json() == {
        "ok": True,
        "output": "Show\n",
        "error": None,
    }
