"""Schéma du simulateur : le projet d'exemple du prototype (v: 1) s'importe et migre en v: 2."""

import copy
import json

import pytest
from pydantic import ValidationError

from packs.simu import schema
from packs.simu.store import EXAMPLE


def _v1() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_v1_migrates_to_v2_with_stable_cue_ids():
    project = schema.load(_v1())
    assert project.v == 2
    assert [c.id for c in project.cues] == ["t1", "t2"]
    assert [c.de for c in project.cues] == [None, None]
    assert len(project.fx) == 10 and sum(g.nb for g in project.gu) == 32


def test_migration_keeps_everything_else():
    doc = _v1()
    dumped = schema.load(copy.deepcopy(doc)).model_dump(exclude_none=True)
    for cue in dumped["cues"]:
        del cue["id"]
    dumped["v"] = 1
    assert json.loads(json.dumps(dumped)) == doc


def test_variant_points_to_its_original_cue():
    doc = _v1()
    variant = copy.deepcopy(doc["cues"][0])
    variant["v"] = "B"
    doc["cues"].append(variant)
    project = schema.load(doc)
    assert project.cues[2].id == "t3" and project.cues[2].de == "t1"


def test_v2_is_read_as_is():
    project = schema.load(schema.load(_v1()).model_dump())
    assert [c.id for c in project.cues] == ["t1", "t2"]


@pytest.mark.parametrize("version", [None, 0, 3, "1"])
def test_unknown_version_is_refused(version):
    doc = _v1()
    doc["v"] = version
    with pytest.raises(schema.SchemaVersionError):
        schema.load(doc)


def test_invalid_content_is_refused():
    doc = _v1()
    doc["fx"][0]["t"] = "laser"
    with pytest.raises(ValidationError):
        schema.load(doc)
    doc = _v1()
    doc["fx"][0]["inconnu"] = 1
    with pytest.raises(ValidationError):
        schema.load(doc)


def test_routes(client):
    example = client.get("/api/simu/exemple").json()
    assert example["v"] == 2 and example["cues"][0]["id"] == "t1"
    assert client.post("/api/simu/import", json=_v1()).json() == example
    bad = client.post("/api/simu/import", json={"v": 1, "cues": []})
    assert bad.status_code == 422


def _with_variants(doc: dict, *brs) -> dict:
    """Ajoute au premier tableau des variantes ; `brs` : leur champ `br` (None = absent)."""
    for i, br in enumerate(brs):
        variant = {**copy.deepcopy(doc["cues"][0]), "id": f"v{i}", "de": doc["cues"][0]["id"], "v": "BCDE"[i]}
        variant.pop("br", None)
        if br:
            variant["br"] = True
        doc["cues"].append(variant)
    return doc


def test_old_files_keep_only_the_first_variant_of_each_cue():
    # Un fichier écrit avant `br` : toutes ses variantes ont l'air gardées.
    doc = _with_variants(schema.load(_v1()).model_dump(exclude_none=True), None, None)
    cues = schema.load(doc).cues
    assert [c.br for c in cues] == [None, None, True, True]


def test_v1_variants_become_drafts():
    doc = _v1()
    doc["cues"].append({**copy.deepcopy(doc["cues"][0]), "v": "B"})
    assert [c.br for c in schema.load(doc).cues] == [None, None, True]


def test_kept_variant_is_respected_and_only_one_stays_kept():
    base = schema.load(_v1()).model_dump(exclude_none=True)
    base["cues"][0]["br"] = True
    cues = schema.load(_with_variants(base, None, None)).cues
    assert [(c.id, c.br) for c in cues] == [("t1", True), ("t2", None), ("v0", None), ("v1", True)]


def test_cue_without_variant_is_always_kept():
    doc = schema.load(_v1()).model_dump(exclude_none=True)
    doc["cues"][1]["br"] = True
    assert schema.load(doc).cues[1].br is None
