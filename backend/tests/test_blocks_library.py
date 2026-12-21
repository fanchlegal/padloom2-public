"""Tests de la façade `pl.*` et du chargement dynamique des blocs bibliothèque
(blocks/library.py) — cf. .dev/DECISIONS.md DEC-15. `library_dir` (conftest.py)
isole ces tests sur un dossier temporaire, jamais le vrai backend/blocks/library/.
"""

import socket

from blocks import library, run_flow
from models import Device
from packs.dmx import transport as dmx

HELLO_BLOCK = '''
BLOCK = {
    "kind": "hello_world",
    "label": "Hello world",
    "category": "Perso",
    "fields": [{"key": "message", "label": "Message", "kind": "text", "default": ""}],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    ctx["message"] = config.get("message", "")
    return "default"
'''


def _write_block(directory, kind: str, source: str) -> None:
    (directory / f"{kind}.py").write_text(source)


def _make_graph(node: dict) -> dict:
    return {
        "nodes": [{"id": "t1", "type": "trigger"}, node],
        "edges": [{"id": "e1", "source": "t1", "target": node["id"]}],
    }


def test_reload_loads_valid_block_into_catalog(library_dir):
    _write_block(library_dir, "hello_world", HELLO_BLOCK)

    errors = library.reload()

    assert errors == []
    assert [b["kind"] for b in library.catalog()] == ["hello_world"]


def test_reload_skips_invalid_block_but_keeps_others(library_dir):
    _write_block(library_dir, "hello_world", HELLO_BLOCK)
    _write_block(library_dir, "broken", "ceci n'est pas du python (((")

    errors = library.reload()

    assert len(errors) == 1
    assert [b["kind"] for b in library.catalog()] == ["hello_world"]


async def test_run_flow_executes_a_library_block(library_dir, db_session):
    _write_block(library_dir, "hello_world", HELLO_BLOCK)
    library.reload()

    graph = _make_graph({"id": "h1", "type": "hello_world", "data": {"message": "coucou"}})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].handle == "default"
    assert log.context["message"] == "coucou"


async def test_library_block_can_call_pl_dmx_send(library_dir, db_session):
    device = Device(name="Test", kind="dmx_artnet", config={"host": "127.0.0.1", "universe": 0})
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)

    _write_block(
        library_dir,
        "custom_dmx",
        """
BLOCK = {"kind": "custom_dmx", "label": "DMX perso", "category": "Perso", "fields": [], "outputs": ["default"]}


async def run(ctx, config, pl):
    await pl.dmx.send(config["device_id"], {1: 200})
    return "default"
""",
    )
    library.reload()

    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        graph = _make_graph({"id": "c1", "type": "custom_dmx", "data": {"device_id": device.id}})
        log = await run_flow(graph, {}, db_session)
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert log.steps[0].handle == "default"
    assert packet[18] == 200


async def test_library_block_exception_becomes_error_step_not_crash(library_dir, db_session):
    _write_block(
        library_dir,
        "boom",
        """
BLOCK = {"kind": "boom", "label": "Boom", "category": "Perso", "fields": [], "outputs": ["default"]}


async def run(ctx, config, pl):
    await pl.dmx.send(999, {1: 1})
    return "default"
""",
    )
    library.reload()

    graph = _make_graph({"id": "b1", "type": "boom"})
    log = await run_flow(graph, {}, db_session)

    assert log.steps[0].error is not None


def test_installed_package_keeps_editor_blocks_in_data_dir(tmp_path, monkeypatch):
    """Paquet installé : l'éditeur n'écrit jamais dans `packs/` (remplacé à la mise à jour). Un bloc
    de pack est en lecture seule ; personnaliser en fait une copie sous un autre nom, imports
    relatifs compris, rangée dans le pack d'origine, et l'original reste tel quel."""
    import pack_loader
    import pytest
    from errors import BlockLibraryError

    monkeypatch.setattr(library, "INSTALLED", True)
    monkeypatch.setattr(library, "DEFAULT_PACK_DIR", tmp_path)
    original = pack_loader.PACKS_DIR / "dmx" / "blocks" / "assign_scene.py"
    before = original.read_text()
    assert "from .." in before  # sinon le test ne prouve plus la réécriture des imports
    try:
        library.reload()
        assert library.get_meta("assign_scene")["readonly"]
        with pytest.raises(BlockLibraryError):
            library.write_source("assign_scene", before + "\n# modifié\n")
        with pytest.raises(BlockLibraryError):
            library.delete_source("assign_scene")

        meta = library.personalize("assign_scene")
        assert meta["kind"] == "assign_scene_perso" and meta["pack"] == "dmx" and not meta["readonly"]
        assert meta["label"].endswith(" (perso)") and not library.errors()
        assert library.personalize("assign_scene")["kind"] == "assign_scene_perso2"
        copy = (tmp_path / "assign_scene_perso.py").read_text()
        assert "from .." not in copy and original.read_text() == before

        library.write_source("assign_scene_perso", copy + "\n# modifié\n")
        library.delete_source("assign_scene_perso")
        assert library.get_meta("assign_scene") and original.exists()

        library.write_source("hello_world", HELLO_BLOCK, pack="dmx")
        assert (tmp_path / "hello_world.py").exists()
        assert library.get_meta("hello_world")["pack"] == "base"
        with pytest.raises(BlockLibraryError):
            library.move_source("hello_world", "dmx")
    finally:
        monkeypatch.undo()
        library.reload()
