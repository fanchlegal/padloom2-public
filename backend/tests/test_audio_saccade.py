import asyncio
import gc

import packs.audio as audio


def test_starting_the_audio_pack_makes_memory_cleanups_rare(monkeypatch):
    """Au seuil d'origine de Python, chaque passage fige la musique (BUG-130)."""
    monkeypatch.setattr(audio.sortie, "load", lambda: None)
    before = gc.get_threshold()
    try:
        asyncio.run(audio.start())
        assert gc.get_threshold()[0] >= 50_000
    finally:
        gc.set_threshold(*before)
