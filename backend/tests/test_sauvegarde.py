import asyncio
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine

import db
from packs.sauvegarde import loop

NOW = datetime(2026, 12, 21, 18, 30)


def _write(path, value):
    with closing(sqlite3.connect(path)) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS t (v)")
        con.execute("INSERT INTO t VALUES (?)", (value,))


def _values(path):
    with closing(sqlite3.connect(path)) as con:
        return [v for (v,) in con.execute("SELECT v FROM t")]


@pytest.fixture
def base(tmp_path):
    path = tmp_path / "padloom2.db"
    _write(path, 0)
    return path


def test_copy_of_an_open_database_holds_only_what_is_committed(base):
    with closing(sqlite3.connect(base)) as writer:
        writer.execute("INSERT INTO t VALUES (1)")  # transaction ouverte, jamais validée
        done = loop.copy(base, NOW)
    assert done == base.parent / "sauvegardes" / "padloom2-2026-12-21-183000.db"
    assert _values(done) == [0]


def test_keeps_the_ten_last_and_never_a_renamed_file(base):
    loop.copy(base, NOW - timedelta(days=1))
    mine = base.parent / "sauvegardes" / "padloom2-avant-tournee.db"
    loop.copies(base)[0].rename(mine)
    for day in range(12):
        _write(base, day)
        loop.copy(base, NOW + timedelta(days=day))
    names = [p.name for p in loop.copies(base)]
    assert len(names) == 10
    assert names[0] == "padloom2-2026-12-23-183000.db" and names[-1] == "padloom2-2027-01-01-183000.db"
    assert mine.exists()


def test_unchanged_database_is_not_copied_again(base):
    assert loop.copy(base, NOW) is not None
    assert loop.copy(base, NOW + timedelta(hours=1)) is None
    assert [p.name for p in (base.parent / "sauvegardes").iterdir()] == ["padloom2-2026-12-21-183000.db"]


@pytest.mark.parametrize("damage", [lambda p: p.write_bytes(b"x" * 5000), lambda p: p.unlink()])
def test_failed_copy_removes_nothing(base, damage):
    for day in range(10):
        _write(base, day)
        loop.copy(base, NOW + timedelta(days=day))
    before = sorted(p.name for p in (base.parent / "sauvegardes").iterdir())
    damage(base)
    with pytest.raises(sqlite3.Error):
        loop.copy(base, NOW + timedelta(days=20))
    assert sorted(p.name for p in (base.parent / "sauvegardes").iterdir()) == before


async def test_loop_reports_a_failure_retries_and_copies_once_a_day(base, monkeypatch, caplog):
    monkeypatch.setattr(loop, "_TICK", 0.01)
    monkeypatch.setattr(loop, "_database", lambda: base)
    refused = base.parent / "sauvegardes"
    refused.write_text("un fichier à la place du dossier")
    with caplog.at_level(logging.ERROR):
        loop.start()
        try:
            await asyncio.sleep(0.1)
            assert f"Sauvegarde de {base} impossible" in caplog.text
            refused.unlink()
            await asyncio.sleep(0.1)
            assert len(loop.copies(base)) == 1
            _write(base, 1)  # changée, mais le jour est le même
            await asyncio.sleep(0.1)
            assert len(loop.copies(base)) == 1
        finally:
            loop.stop()


@pytest.mark.parametrize("url", ["sqlite://", "sqlite:///:memory:"])
def test_nothing_to_copy_without_a_database_file(monkeypatch, url):
    monkeypatch.setattr(db, "engine", create_engine(url))
    assert loop._database() is None


def test_other_databases_are_left_alone(monkeypatch):
    class Url:
        database = "padloom2"

        def get_backend_name(self):
            return "postgresql"

    monkeypatch.setattr(db, "engine", type("Engine", (), {"url": Url()}))
    assert loop._database() is None
