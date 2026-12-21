"""SIMU-03 : le direct — décodage Art-Net et OSC, dernier état seulement, « Signal perdu »."""

import shutil
import subprocess
from pathlib import Path

import pytest
from pythonosc.osc_bundle_builder import IMMEDIATELY, OscBundleBuilder
from pythonosc.osc_message_builder import OscMessageBuilder

from packs.simu import live

ROOT = Path(__file__).resolve().parents[2]


def artnet(universe: int, data: bytes) -> bytes:
    """Même trame que celle du pack dmx (recopiée : un pack n'importe pas un autre pack)."""
    return (
        b"Art-Net\x00\x00\x50\x00\x0e\x00\x00"
        + bytes([universe & 0xFF, (universe >> 8) & 0x7F])
        + bytes([len(data) >> 8, len(data) & 0xFF])
        + data
    )


def osc(address: str, *args) -> bytes:
    b = OscMessageBuilder(address)
    for a in args:
        b.add_arg(a)
    return b.build().dgram


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(live, "_frames", {})
    monkeypatch.setattr(live, "_osc", [])
    monkeypatch.setattr(live, "_last_at", None)
    monkeypatch.setattr(live, "_dirty", False)
    monkeypatch.setattr(live, "_sent_signal", None)


def test_decode_artnet():
    assert live.decode_artnet(artnet(0, bytes([10, 20]))) == (0, bytes([10, 20]))
    assert live.decode_artnet(artnet(300, bytes(512)))[0] == 300  # Net + SubUni
    assert live.decode_artnet(b"Art-Net\x00\x00\x20" + bytes(10)) is None  # ArtPoll
    assert live.decode_artnet(b"n'importe quoi") is None


def test_short_frame_is_padded_and_only_changes_are_sent():
    live.receive_artnet(artnet(1, bytes([255, 128])), now=10.0)
    m = live.next_message(now=10.0)
    assert m["signal"] is True and m["univers"]["1"][:3] == [255, 128, 0] and len(m["univers"]["1"]) == 512
    live.receive_artnet(artnet(1, bytes([255, 128])), now=10.5)  # renvoi d'état identique
    assert live.next_message(now=10.5) is None


def test_only_the_last_state_is_sent():
    for v in range(10):
        live.receive_artnet(artnet(0, bytes([v])), now=1.0)
    assert live.next_message(now=1.0)["univers"]["0"][0] == 9
    assert live.next_message(now=1.0) is None


def test_signal_lost_after_silence():
    assert live.signal(now=0.0) is False  # rien reçu
    live.receive_artnet(artnet(0, bytes([1])), now=100.0)
    live.next_message(now=100.0)
    assert live.signal(now=101.4) is True  # le renvoi d'une seconde peut avoir un peu de retard
    assert live.next_message(now=101.4) is None
    assert live.next_message(now=101.6) == {"signal": False}  # perte annoncée une fois
    assert live.next_message(now=102.0) is None
    live.receive_artnet(artnet(0, bytes([1])), now=102.0)
    assert live.next_message(now=102.0) == {"signal": True}  # retour, niveaux inchangés


def test_decode_osc():
    assert live.decode_osc(osc("/simu/tableau", 2)) == [["/simu/tableau", [2]]]
    assert live.decode_osc(osc("/autre/chose", 1)) == []
    b = OscBundleBuilder(IMMEDIATELY)
    b.add_content(OscMessageBuilder("/simu/tableau").build())
    b.add_content(OscMessageBuilder("/pad/1").build())
    assert live.decode_osc(b.build().dgram) == [["/simu/tableau", []]]


def test_osc_commands_are_forwarded_once():
    live.receive_osc(osc("/simu/tableau", "Nuit"))
    assert live.next_message(now=0.0)["osc"] == [["/simu/tableau", ["Nuit"]]]
    assert live.next_message(now=0.0) is None


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_frames_to_levels():
    """Des canaux reçus aux niveaux d'un tableau : `packs/simu/ui/live.test.mjs`."""
    run = subprocess.run(["node", "--test", "packs/simu/ui/live.test.mjs"], cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
