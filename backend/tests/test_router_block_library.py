"""Tests des endpoints /api/block-library (CRUD sur fichiers, cf.
blocks/library.py et .dev/DECISIONS.md DEC-15). `library_dir` (conftest.py)
isole ces tests sur un dossier temporaire.
"""

import pack_loader

HELLO_SOURCE = '''
BLOCK = {
    "kind": "hello_world",
    "label": "Hello world",
    "category": "Perso",
    "fields": [],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    return "default"
'''


def test_create_list_get_update_delete_block(client, library_dir):
    res = client.get("/api/block-library")
    assert res.status_code == 200
    assert res.json() == {"blocks": [], "errors": {}}

    res = client.post("/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE})
    assert res.status_code == 201
    assert res.json()["meta"]["kind"] == "hello_world"

    res = client.get("/api/block-library")
    assert [b["kind"] for b in res.json()["blocks"]] == ["hello_world"]

    res = client.get("/api/block-library/hello_world")
    assert res.status_code == 200
    assert "async def run" in res.json()["source"]

    updated_source = HELLO_SOURCE.replace("Hello world", "Hello world 2")
    res = client.put("/api/block-library/hello_world", json={"source": updated_source})
    assert res.status_code == 200
    assert res.json()["meta"]["label"] == "Hello world 2"

    res = client.delete("/api/block-library/hello_world")
    assert res.status_code == 204
    assert client.get("/api/block-library/hello_world").status_code == 404


def test_create_rejects_invalid_kind_slug(client, library_dir):
    res = client.post("/api/block-library", json={"kind": "Hello World!", "source": HELLO_SOURCE})
    assert res.status_code == 400


def test_create_rejects_collision_with_native_block_kind(client, library_dir):
    res = client.post("/api/block-library", json={"kind": "script", "source": HELLO_SOURCE})
    assert res.status_code == 400


def test_create_rejects_duplicate_kind(client, library_dir):
    client.post("/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE})
    res = client.post("/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE})
    assert res.status_code == 400


def test_update_with_broken_source_rolls_back(client, library_dir):
    client.post("/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE})

    res = client.put("/api/block-library/hello_world", json={"source": "ceci n'est pas du python ((("})
    assert res.status_code == 400

    res = client.get("/api/block-library/hello_world")
    assert res.status_code == 200
    assert "async def run" in res.json()["source"]  # code précédent restauré


def test_reload_endpoint_rescans_disk(client, library_dir):
    (library_dir / "manual.py").write_text(HELLO_SOURCE.replace("hello_world", "manual"))

    res = client.post("/api/block-library/reload")

    assert res.status_code == 200
    assert [b["kind"] for b in res.json()["blocks"]] == ["manual"]


def test_get_delete_unknown_block_is_404(client, library_dir):
    assert client.get("/api/block-library/nope").status_code == 404
    assert client.delete("/api/block-library/nope").status_code == 404


def test_a_select_field_exposes_its_display_labels_through_the_api(client):
    # Les valeurs stockées (`restore`/`keep`) ne changent pas ; l'interface affiche les libellés.
    blocks = {b["kind"]: b for b in client.get("/api/block-library").json()["blocks"]}
    at_end = next(f for f in blocks["effect_fixtures"]["fields"] if f["key"] == "at_end")

    assert at_end["options"] == ["restore", "keep"]
    assert at_end["option_labels"] == {
        "restore": "Revenir à la valeur d'avant",
        "keep": "Laisser la dernière valeur",
    }


def test_a_json_field_exposes_its_grid_columns_through_the_api(client):
    blocks = {b["kind"]: b for b in client.get("/api/block-library").json()["blocks"]}
    channels = next(f for f in blocks["dmx_channels"]["fields"] if f["key"] == "channels")

    assert [c["key"] for c in channels["columns"]] == ["channel", "source", "value"]
    assert channels["columns"][1]["options"] == ["fixed", "v", "x", "y"]


# Blocs qui masquent encore un champ selon la valeur d'un autre — la signature d'un bloc qui
# porte deux formulaires, donc deux métiers (invariant 3). Chacun avec sa raison d'être encore là.
# Cette liste ne doit que RÉTRÉCIR : cf. `DETTE-BLOC-ACTION-01` dans `.dev/TASKS.md`.
_BLOCKS_WITH_HIDDEN_FIELDS = {
    "audio_set_volume": "`source` fixe/fader masque `value` — paramètre, pas deux métiers",
    "submaster": "`source` fixe/fader masque `value` — paramètre, pas deux métiers",
}


def test_no_new_block_wears_two_different_sets_of_fields(client):
    """Invariant 3 (CAHIER_DES_CHARGES.md §2) : deux comportements = deux briques.

    La signature mécanique de la violation, ce n'est pas un champ nommé `mode` — c'est un champ
    dont la valeur **masque d'autres champs** : le bloc porte alors deux formulaires. C'est ce
    qui a fait scinder `dmx_output` en `dmx_channels`/`dmx_roles` et `effect` en
    `effect_fixtures`/`effect_channels`.

    Le reste est une liste fermée, documentée ci-dessus : ce test attrape un bloc NEUF qui
    recommencerait, sans forcer à tout scinder d'un coup.

    `audio_output.mode` (exclusif/superposé) et `select_fixture.mode` (remplace/ajoute/bascule)
    n'y sont pas : ils règlent **comment** la brique fait son unique métier et ne masquent rien.
    """
    branching = {
        b["kind"]
        for b in client.get("/api/block-library").json()["blocks"]
        for f in b["fields"]
        if f.get("show_if")
    }
    assert branching <= set(_BLOCKS_WITH_HIDDEN_FIELDS), (
        f"nouveau bloc à deux formulaires : {sorted(branching - set(_BLOCKS_WITH_HIDDEN_FIELDS))}"
    )


def test_create_block_in_chosen_pack(client, tmp_path, monkeypatch):
    from blocks import library

    monkeypatch.setattr(pack_loader, "PACKS_DIR", tmp_path)
    (tmp_path / "midi").mkdir()
    library.reload()

    res = client.post(
        "/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE, "pack": "midi"}
    )
    assert res.status_code == 201
    assert (tmp_path / "midi" / "blocks" / "hello_world.py").exists()
    assert res.json()["meta"]["pack"] == "midi"

    res = client.post(
        "/api/block-library", json={"kind": "autre_bloc", "source": HELLO_SOURCE, "pack": "nope"}
    )
    assert res.status_code == 422 or res.status_code == 400
    monkeypatch.undo()
    library.reload()


def test_move_block_to_other_pack(client, tmp_path, monkeypatch):
    from blocks import library

    monkeypatch.setattr(pack_loader, "PACKS_DIR", tmp_path)
    (tmp_path / "base" / "blocks").mkdir(parents=True)
    (tmp_path / "midi").mkdir()
    monkeypatch.setattr(library, "DEFAULT_PACK_DIR", tmp_path / "base" / "blocks")
    library.reload()

    client.post("/api/block-library", json={"kind": "hello_world", "source": HELLO_SOURCE})
    res = client.post("/api/block-library/hello_world/move", json={"pack": "midi"})
    assert res.status_code == 200
    assert res.json()["meta"]["pack"] == "midi"
    assert not (tmp_path / "base" / "blocks" / "hello_world.py").exists()
    assert (tmp_path / "midi" / "blocks" / "hello_world.py").exists()

    assert client.post("/api/block-library/hello_world/move", json={"pack": "nope"}).status_code == 400
    monkeypatch.undo()
    library.reload()
