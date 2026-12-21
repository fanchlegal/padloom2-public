"""Registre d'entités (`entities.py`) et endpoint générique — cf. tâche R1.

Le point à protéger : ajouter un type d'entité ne doit rien coûter au frontend. Donc un
`kind` inconnu doit échouer proprement, et chaque `kind` connu doit renvoyer la même forme
`{id, name}` quelle que soit la table derrière.
"""

import pytest

import entities


def test_every_registered_kind_answers_with_id_and_name(client):
    kinds = [m["kind"] for m in client.get("/api/entities").json()]
    assert kinds, "aucun listeur enregistré — entity_sources.register_all() n'a pas tourné"
    for kind in kinds:
        rows = client.get(f"/api/entities/{kind}", params={"project_id": 1}).json()
        assert isinstance(rows, list)
        for row in rows:
            assert "id" in row and "name" in row, f"{kind} : forme inattendue {row}"


def test_unknown_kind_is_a_404_not_a_crash(client):
    assert client.get("/api/entities/pizza").status_code == 404


def test_devices_carry_their_kind_for_client_side_filtering(client):
    # C'est ce qui remplace `device_kinds` : un bloc DMX filtre sur cet attribut plutôt
    # que d'avoir son propre type de champ.
    client.post("/api/devices", json={"name": "Art-Net", "kind": "dmx_artnet", "config": {}, "project_id": 1})
    client.post("/api/devices", json={"name": "Launchpad", "kind": "midi", "config": {}, "project_id": 1})

    rows = client.get("/api/entities/device", params={"project_id": 1}).json()
    assert {r["name"]: r["kind"] for r in rows} == {"Art-Net": "dmx_artnet", "Launchpad": "midi"}


def test_entities_are_scoped_to_the_project(client):
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    client.post("/api/entities/scene", json={"name": "Ici", "project_id": 1})
    client.post("/api/entities/scene", json={"name": "Ailleurs", "project_id": other})

    names = [r["name"] for r in client.get("/api/entities/scene", params={"project_id": 1}).json()]
    assert names == ["Ici"]


def test_audio_channel_uses_its_name_as_id(client):
    # Kind « virtuel » : pas une table, et l'id est une chaîne — un champ `ref` sur ce kind
    # stocke donc le nom du groupe, pas un entier.
    view = client.post("/api/views", json={"name": "V", "project_id": 1}).json()
    widget = client.post(
        "/api/widgets", json={"view_id": view["id"], "kind": "pad", "layout": {"col": 0, "row": 0}}
    ).json()
    graph = {
        "nodes": [{"id": "a", "type": "audio_output", "data": {"channel": "ambiance", "file": "x.wav"}}],
        "edges": [],
    }
    client.put(f"/api/widgets/{widget['id']}/block-flow", json={"graph_data": graph})

    rows = client.get("/api/entities/audio_channel").json()
    assert {"id": "ambiance", "name": "ambiance"} in rows


def test_registering_a_new_kind_costs_nothing_to_the_endpoint(client):
    # La promesse de R1, vérifiée : un pack qui déclare son propre type d'entité en R4
    # n'aura ni routeur ni schéma à écrire.
    entities.register("thermostat", lambda session, project_id: [{"id": 7, "name": "Salon"}])
    try:
        assert client.get("/api/entities/thermostat").json() == [{"id": 7, "name": "Salon"}]
        assert "thermostat" in [m["kind"] for m in client.get("/api/entities").json()]
    finally:
        entities._REGISTRY.pop("thermostat")


@pytest.mark.parametrize(
    "block_kind, field_key, entity",
    [
        ("dmx_channels", "device_id", "device"),
        ("select_fixture", "fixture_ids", "fixture"),
        ("recall_scene", "scene_id", "scene"),
        ("switch_view", "target_view_id", "view"),
        ("play_sequence", "sequence_id", "sequence"),
        ("audio_output", "channel", "audio_channel"),
    ],
)
def test_blocks_declare_ref_fields_against_registered_kinds(client, block_kind, field_key, entity):
    """Un champ `ref` qui viserait un `kind` non enregistré afficherait un menu vide sans
    la moindre erreur — d'où cette vérification, que le frontend ne peut pas faire."""
    blocks = {b["kind"]: b for b in client.get("/api/block-library").json()["blocks"]}
    field = next(f for f in blocks[block_kind]["fields"] if f["key"] == field_key)
    assert field["type"] == "ref"
    assert field["entity"] == entity
    assert entity in entities.kinds()


# ── CRUD générique (R3) ──────────────────────────────────────────────────────


def test_create_read_update_delete_any_kind(client):
    created = client.post(
        "/api/entities/fixture",
        json={
            "name": "Face",
            "project_id": 1,
            "data": {"device_id": _a_device(client), "base_channel": 10, "roles": {"red": 0}},
        },
    )
    assert created.status_code == 201
    entity = created.json()
    assert entity["kind"] == "fixture" and entity["data"]["base_channel"] == 10

    assert client.get(f"/api/entities/fixture/{entity['id']}").json()["name"] == "Face"

    patched = client.patch(f"/api/entities/fixture/{entity['id']}", json={"name": "Contre"})
    assert patched.status_code == 200 and patched.json()["name"] == "Contre"
    # `data` non fourni : inchangé.
    assert patched.json()["data"]["base_channel"] == 10

    assert client.delete(f"/api/entities/fixture/{entity['id']}").status_code == 204
    assert client.get(f"/api/entities/fixture/{entity['id']}").status_code == 404


def test_an_entity_only_answers_under_its_own_kind(client):
    # Le `kind` fait partie de l'identité maintenant que tout partage une table : sans ça,
    # un id de Scene répondrait sur /api/entities/fixture/{id} et on lirait son `data`
    # comme celui d'un projecteur.
    scene = client.post("/api/entities/scene", json={"name": "Noir", "project_id": 1}).json()

    assert client.get(f"/api/entities/scene/{scene['id']}").status_code == 200
    assert client.get(f"/api/entities/fixture/{scene['id']}").status_code == 404
    assert client.delete(f"/api/entities/fixture/{scene['id']}").status_code == 404


def test_pack_validator_rejects_an_incoherent_payload(client):
    # La validation des anciens schémas Pydantic (FixtureProfileCreate) est reprise par un
    # validateur enregistré avec le kind — le noyau, lui, ne sait pas ce qu'est un rôle.
    resp = client.post(
        "/api/entities/fixture_profile",
        json={"name": "PAR", "data": {"channel_count": 3, "roles": {"blue": 7}}},
    )
    assert resp.status_code == 422
    assert "blue" in resp.json()["detail"]


def test_pack_validator_normalizes_what_it_accepts(client):
    # channel_count absent : déduit du plus grand décalage + 1, comme avant R3.
    resp = client.post(
        "/api/entities/fixture_profile",
        json={"name": "RGB", "data": {"roles": {"red": 0, "green": 1, "blue": 2}}},
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["channel_count"] == 3


def test_creating_a_fixture_on_a_missing_device_is_refused(client):
    resp = client.post(
        "/api/entities/fixture",
        json={"name": "Orpheline", "project_id": 1, "data": {"device_id": 999, "base_channel": 1}},
    )
    assert resp.status_code == 404


def _a_device(client) -> int:
    return client.post(
        "/api/devices",
        json={"name": "Univers", "kind": "dmx_artnet", "config": {}, "project_id": 1},
    ).json()["id"]


def test_a_kind_declares_its_fields_so_the_frontend_can_render_a_page(client):
    """La promesse de R3 : un pack déclare un `kind` et obtient sa page d'édition sans qu'on
    écrive une ligne de frontend. Les champs sont dans le vocabulaire figé (invariant 4)."""
    ALLOWED = {"text", "number", "bool", "select", "color", "json", "python", "ref"}
    by_kind = {m["kind"]: m for m in client.get("/api/entities").json()}

    assert by_kind["fixture"]["editable"] is True
    assert by_kind["fixture"]["label"] == "Projecteurs"
    assert [f["key"] for f in by_kind["fixture"]["fields"]] == [
        "device_id", "base_channel", "roles", "category"
    ]
    # Un kind virtuel (pas une table) est listable mais pas éditable.
    assert by_kind["audio_channel"]["editable"] is False

    for meta in by_kind.values():
        for field in meta["fields"]:
            assert field["type"] in ALLOWED, f"{meta['kind']}.{field['key']} : {field['type']}"


def test_each_kind_says_which_pack_declares_it(client):
    """Sert à masquer un pack dans l'interface d'un projet (DEC-87) : la navigation doit pouvoir
    dire quelles entrées appartiennent à quel pack. Estampillé par le chargeur, pas par le pack
    lui-même — un pack n'a pas à se nommer pour ça."""
    by_kind = {k["kind"]: k for k in client.get("/api/entities").json()}

    assert by_kind["fixture"]["pack"] == "dmx"
    assert by_kind["scene"]["pack"] == "dmx"
    assert by_kind["sequence"]["pack"] == "sequences"
    assert by_kind["audio_channel"]["pack"] == "audio"

    # Ce que le noyau déclare lui-même n'appartient à aucun pack, donc n'est jamais masquable.
    for kind in ("device", "view", "widget", "pack_visibility"):
        assert by_kind[kind]["pack"] is None, kind


def test_pack_visibility_is_stored_per_project_without_a_new_table(client):
    """Le réglage vit dans la table générique `Entity` : ni migration, ni colonne de plus sur
    `Project` (invariant 2)."""
    created = client.post(
        "/api/entities/pack_visibility",
        json={"name": "packs", "project_id": 1, "data": {"hidden": ["dmx", "audio"]}},
    )
    assert created.status_code == 201, created.text

    rows = client.get("/api/entities/pack_visibility?project_id=1").json()
    assert [r["hidden"] for r in rows] == [["dmx", "audio"]]

    # Un autre projet ne voit pas le réglage du premier.
    other = client.post("/api/projects", json={"name": "Autre"}).json()["id"]
    assert client.get(f"/api/entities/pack_visibility?project_id={other}").json() == []


def test_pack_visibility_never_appears_in_the_navigation(client):
    """`editable=False` et pas de page : le réglage se prend sur la page Projets, il ne doit pas
    se retrouver comme une entrée de menu à côté des Mémoires."""
    meta = {k["kind"]: k for k in client.get("/api/entities").json()}["pack_visibility"]
    assert meta["editable"] is False
    assert meta["page"] is None
