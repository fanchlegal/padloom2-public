"""Pack `projection` : les surtitres, leur place, ce qu'en reçoivent l'écran et la régie."""

import io

import pytest

from packs.projection import screen, surtitles
from test_projection import _pad, _press, store  # noqa: F401  (`store` remet l'état à zéro)


def _list(client, text: str, name: str = "Acte 1", **data) -> int:
    body = {"name": name, "project_id": 1, "data": {"texte": text, **data}}
    return client.post("/api/entities/surtitres", json=body).json()["id"]


def _edit(client, list_id: int, text: str, **more) -> None:
    client.patch(f"/api/entities/surtitres/{list_id}", json={"data": {"texte": text}, **more})


class _Booth:
    """Les quatre pads d'une liste, et ce que l'écran reçoit."""

    def __init__(self, client, list_id: int | None) -> None:
        self.client, self.list_id = client, list_id

    def _do(self, kind: str, **data) -> str | None:
        flow = _press(self.client, _pad(self.client, (kind, {"liste": self.list_id, **data})))
        assert not [step for step in flow["steps"] if step["error"]]
        return flow["context"].get("projection_error")

    def next(self):
        return self._do("surtitle_next")

    def previous(self):
        return self._do("surtitle_previous")

    def goto(self, n):
        return self._do("surtitle_goto", numero=n)

    def clear(self):
        return self._do("surtitle_clear")


def _seen(client) -> str | None:
    with client.websocket_connect("/ws/projection") as ws:
        shown = ws.receive_json()["surtitre"]
    return shown and shown["texte"]


def _regie(client, view: int | None = None) -> dict:
    with client.websocket_connect("/ws/projection/surtitres" + (f"?vue={view}" if view else "")) as ws:
        return ws.receive_json()


def test_one_surtitle_per_paragraph_and_a_dash_for_an_empty_one():
    assert surtitles.split("\n\n Un\r\ndeux \r\n\r\n\r\n \t \r\nTrois\n\n-\n\n— Oui.\n— Non.\n") == [
        "Un\ndeux",
        "Trois",
        "",
        "— Oui.\n— Non.",
    ]
    assert surtitles.split("Un\u2028deux\u2029\u2029\u00a0\nТри\x0b« <b>4</b> »") == ["Un\ndeux", "Три\n« <b>4</b> »"]
    assert surtitles.split(" \n\n") == []


def test_forward_back_and_both_ends(client):
    pads = _Booth(client, _list(client, "Un\n\nDeux\n\nTrois"))
    assert pads.previous() is None and _seen(client) is None  # avant le premier : rien
    for expected in ("Un", "Deux", "Trois", None, None):
        assert pads.next() is None
        assert _seen(client) == expected
    for expected in ("Trois", "Deux", "Un", None, None):
        pads.previous()
        assert _seen(client) == expected
    pads.next()
    assert _seen(client) == "Un"


def test_clearing_keeps_the_place(client):
    pads = _Booth(client, _list(client, "Un\n\nDeux\n\nTrois"))
    pads.goto(2)
    pads.clear()
    assert _seen(client) is None
    pads.previous()
    assert _seen(client) == "Deux"  # celui qu'on vient d'effacer
    pads.clear()
    pads.next()
    assert _seen(client) == "Trois"


def test_an_empty_surtitle_is_a_step_of_its_own(client):
    pads = _Booth(client, _list(client, "Un\n\n-\n\nTrois"))
    seen = []
    for _ in range(3):
        pads.next()
        seen.append(_seen(client))
    assert seen == ["Un", "", "Trois"]


def test_going_to_a_number(client):
    pads = _Booth(client, _list(client, "Un\n\nDeux\n\nTrois"))
    pads.goto(3)
    assert _seen(client) == "Trois"
    for wrong in (4, -1, None, "x"):
        assert pads.goto(wrong)
        assert _seen(client) == "Trois"  # l'écran ne bouge pas
    assert pads.goto(0) is None
    assert _seen(client) is None
    pads.next()
    assert _seen(client) == "Un"


def test_each_list_keeps_its_own_place(client):
    act = _Booth(client, _list(client, "Un\n\nDeux\n\nTrois"))
    song = _Booth(client, _list(client, "La\n\nSi", name="Chant"))
    act.next()
    song.next()
    assert _seen(client) == "La"
    act.next()
    assert _seen(client) == "Deux"
    song.previous()
    assert _seen(client) == "La"


def test_an_empty_or_missing_list_never_reaches_the_audience(client):
    good = _Booth(client, _list(client, "Un\n\nDeux"))
    empty, gone = _list(client, " \n"), _list(client, "Parti", name="Autre")
    client.delete(f"/api/entities/surtitres/{gone}")
    good.next()
    for list_id in (empty, gone, None, "x"):
        for press in ("next", "previous"):
            assert getattr(_Booth(client, list_id), press)()
        assert _Booth(client, list_id).goto(1)
        assert _seen(client) == "Un"

    client.delete(f"/api/entities/surtitres/{good.list_id}")  # celle qui est à l'écran
    assert _seen(client) is None
    assert good.next()
    assert _regie(client)["liste"] is None


def test_a_correction_shows_up_and_keeps_the_place(client):
    list_id = _list(client, "Un\n\nDeu\n\nTrois\n\nQuatre")
    pads = _Booth(client, list_id)
    pads.goto(2)
    _edit(client, list_id, "Un\n\nDeux\n\nTrois\n\nQuatre")
    assert _seen(client) == "Deux"
    _edit(client, list_id, "Zéro\n\nUn et demi\n\nUn\n\nDeux\n\nTrois\n\nQuatre")
    assert _seen(client) == "Deux" and _regie(client)["n"] == 4
    _edit(client, list_id, "Un\n\nDeux !\n\nTrois\n\nQuatre")  # corrigé, et deux retirés avant
    assert _seen(client) == "Deux !"
    _edit(client, list_id, "Un\n\nTrois\n\nQuatre")  # retiré : plus rien, et le suivant reste le suivant
    assert _seen(client) is None
    pads.next()
    assert _seen(client) == "Trois"
    _edit(client, list_id, "")
    assert _seen(client) is None


def test_the_place_follows_even_when_nobody_was_watching(client):
    list_id = _list(client, "Un\n\nDeux\n\nTrois")
    pads = _Booth(client, list_id)
    pads.goto(2)
    _edit(client, list_id, "Zéro\n\nUn\n\nDeux\n\nTrois")
    pads.next()
    assert _seen(client) == "Trois"


def test_a_new_list_does_not_inherit_the_place_of_a_deleted_one(client):
    old = _list(client, "Un\n\nDeux\n\nTrois")
    _Booth(client, old).goto(3)
    client.delete(f"/api/entities/surtitres/{old}")
    new = _list(client, "La\n\nSi", name="Chant")
    assert new == old  # SQLite redonne le numéro libéré
    _Booth(client, new).next()
    assert _seen(client) == "La"


def test_the_screen_hears_a_press_at_once_and_the_text_is_untouched(client):
    text = "« L’été » <script>alert(1)</script> &amp;\nПривет — مرحبا"
    pads = _Booth(client, _list(client, text, taille=12, hauteur=0))
    with client.websocket_connect("/ws/projection") as ws:
        assert ws.receive_json() == {"fond": None, "surtitre": None}  # rien demandé : la page garde le sien
        pads.next()
        assert ws.receive_json()["surtitre"] == {
            "liste": pads.list_id,
            "n": 1,
            "texte": text,
            "taille": 12,
            "hauteur": 0,
        }


def test_the_background_and_the_surtitles_do_not_touch_each_other(client):
    pads = _Booth(client, _list(client, "Un\n\nDeux"))
    pads.next()
    _press(client, _pad(client, ("project_black", {"fade": 0})))
    assert _seen(client) == "Un"
    before = screen.state()
    pads.next()
    pads.clear()
    assert screen.state() == before


def test_panic_clears_the_surtitle_even_before_any_was_asked(client):
    _press(client, _pad(client, ("panic", {})))
    with client.websocket_connect("/ws/projection") as ws:
        assert ws.receive_json()["surtitre"]["texte"] is None  # et non « garde le tien »
    pads = _Booth(client, _list(client, "Un\n\nDeux"))
    pads.next()
    _press(client, _pad(client, ("panic", {})))
    assert _seen(client) is None
    pads.next()
    assert _seen(client) == "Deux"


def test_the_booth_sees_the_current_and_the_next_and_is_not_a_screen(client):
    list_id = _list(client, "Un\n\nDeux")
    view = client.post("/api/views", json={"name": "Régie", "project_id": 1}).json()["id"]
    assert _regie(client, view) == {"liste": "Acte 1", "n": 0, "total": 2, "texte": None, "suivant": "Un"}
    pads = _Booth(client, list_id)
    with client.websocket_connect(f"/ws/projection/surtitres?vue={view}") as ws:
        ws.receive_json()
        pads.next()
        assert ws.receive_json() == {"liste": "Acte 1", "n": 1, "total": 2, "texte": "Un", "suivant": "Deux"}
        ws.send_json({"etat": "ok", "son": True})
        pads.next()
        assert ws.receive_json() == {"liste": "Acte 1", "n": 2, "total": 2, "texte": "Deux", "suivant": None}
        assert client.get("/api/projection/ecrans").json()["ecrans"] == []


def test_the_booth_does_not_guess_between_two_lists(client):
    _list(client, "Un"), _list(client, "La", name="Chant")
    view = client.post("/api/views", json={"name": "Régie", "project_id": 1}).json()["id"]
    assert _regie(client, view)["liste"] is None


def test_a_restarted_server_takes_its_place_back_from_an_open_screen(client):
    list_id = _list(client, "Un\n\nDeux\n\nTrois")
    report = {"etat": "ok", "son": True, "surtitre": {"liste": list_id, "n": 2, "visible": True}}
    with client.websocket_connect("/ws/projection") as ws:
        assert ws.receive_json()["surtitre"] is None
        ws.send_json(report)
        assert ws.receive_json()["surtitre"]["texte"] == "Deux"
        _Booth(client, list_id).next()
        assert ws.receive_json()["surtitre"]["texte"] == "Trois"
        ws.send_json(report)  # une réponse en retard ne ramène pas en arrière
    assert _seen(client) == "Trois"


@pytest.mark.parametrize("seen", [None, 3, {}, {"liste": "x", "n": 1}, {"liste": 1, "n": None}])
def test_a_strange_report_is_ignored(client, seen):
    with client.websocket_connect("/ws/projection") as ws:
        ws.receive_json()
        ws.send_json({"etat": "ok", "son": True, "surtitre": seen})
    assert _seen(client) is None


def test_settings_are_kept_within_bounds(client):
    made = client.get(f"/api/entities/surtitres/{_list(client, 'Un', taille=400, hauteur='x')}").json()
    assert made["data"] == {"texte": "Un", "taille": 30, "hauteur": 100}
    wrong = {"name": "x", "project_id": 1, "data": {"texte": ["Un"]}}
    assert client.post("/api/entities/surtitres", json=wrong).status_code == 422


def test_lists_travel_with_the_project(client):
    first, second = _list(client, "Un\n\nDeux", taille=9), _list(client, "La\n\nSi", name="Chant")
    view = client.post("/api/views", json={"name": "Régie", "project_id": 1}).json()["id"]
    widget = client.post("/api/widgets", json={"view_id": view, "kind": "pad"}).json()["id"]
    graph = {
        "nodes": [
            {"id": "t", "type": "trigger"},
            {"id": "b", "type": "surtitle_goto", "data": {"liste": second, "numero": 2}},
        ],
        "edges": [{"id": "e", "source": "t", "target": "b"}],
    }
    client.put(f"/api/widgets/{widget}/block-flow", json={"graph_data": graph})
    data = client.get("/api/projects/1/export").content
    done = client.post("/api/projects/import", files={"file": ("p.zip", io.BytesIO(data), "application/zip")})
    project = done.json()["project_id"]

    lists = client.get("/api/entities/surtitres", params={"project_id": project}).json()
    assert [(row["name"], row["nombre"]) for row in lists] == [("Acte 1", 2), ("Chant", 2)]
    assert not {row["id"] for row in lists} & {first, second}
    copy = client.get(f"/api/entities/surtitres/{lists[0]['id']}").json()
    assert copy["data"] == {"texte": "Un\n\nDeux", "taille": 9, "hauteur": 100}
    new_view = client.get("/api/views", params={"project_id": project}).json()[0]["id"]
    pad = client.get(f"/api/views/{new_view}").json()["widgets"][0]["id"]
    flow = client.get(f"/api/widgets/{pad}/block-flow").json()["graph_data"]
    assert flow["nodes"][1]["data"]["liste"] == lists[1]["id"]  # la liste copiée, pas l'originale


def test_the_page_can_try_a_text(client):
    answer = client.post("/api/projection/surtitres/decoupe", json={"texte": "Un\n\n-\n\nDeux"})
    assert answer.json() == ["Un", "", "Deux"]
