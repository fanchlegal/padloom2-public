"""L'éditeur de séquences et le moteur nomment les mêmes blocs à fondu (BUG-109) : la liste de
l'éditeur citait encore un bloc disparu, et les nouveaux blocs DMX sautaient au lieu de fondre."""

import re
from pathlib import Path

from blocks import library

from packs.sequences import engine

SEQUENCES = Path(__file__).resolve().parents[2] / "packs" / "sequences"


def test_the_editor_and_the_engine_agree_on_blocks_that_fade_over_their_duration():
    source = (SEQUENCES / "ui" / "timeline.ts").read_text()
    names = re.search(r"FADE_FROM_DURATION = new Set\(\[(.*?)\]\)", source, re.S)
    assert names
    assert set(re.findall(r"'(\w+)'", names[1])) == engine._FADE_FROM_DURATION


def test_the_block_offered_first_by_the_editor_exists():
    source = (SEQUENCES / "pages" / "sequence-editor" / "Page.svelte").read_text()
    offered = re.search(r"addKind = '(\w+)' in lk", source)
    assert offered and library.get_meta(offered[1])

