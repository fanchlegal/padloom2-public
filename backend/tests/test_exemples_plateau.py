"""Le plateau 3D du projet « Exemples » : chaque projecteur y est, avec les niveaux de sa mémoire."""

from packs.exemples.contenu import build
from packs.simu import schema


def test_le_plateau_montre_tous_les_projecteurs():
    entites = build().archive.entities
    spectacle = schema.load(next(e.data for e in entites if e.kind == "simu_show"))
    projecteurs = {e.id: e for e in entites if e.kind == "fixture"}
    assert {f.fixture_id for f in spectacle.fx} == set(projecteurs)
    memoires = {e.id: {x["channel"]: x["value"] for x in e.data["entries"]} for e in entites if e.kind == "scene"}
    for cue in spectacle.cues:
        for f in spectacle.fx:
            # Sinon le simulateur réécrirait la mémoire, ou le tableau, à sa première ouverture.
            assert f.ad == projecteurs[f.fixture_id].data["base_channel"]
            assert round(cue.lv.get(str(f.id), 0) * 2.55) == memoires[cue.scene_id][f.ad]
        assert set(cue.pl) <= {str(i.id) for i in spectacle.it}
