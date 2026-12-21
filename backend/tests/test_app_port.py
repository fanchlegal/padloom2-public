"""Le port de l'app à double-cliquer : suivant libre si pris, retenu d'un lancement à l'autre."""

import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deploy" / "app"))
from padloom2_app import port


def _listening() -> socket.socket:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    return s


def test_free_from_skips_a_taken_port() -> None:
    with _listening() as s:
        busy = s.getsockname()[1]
        assert port.taken(busy)
        assert port.free_from(busy) > busy
        assert not port.is_padloom(busy)  # répond, mais pas en HTTP padloom2


def test_remembered_defaults_to_8000(tmp_path: Path) -> None:
    f = tmp_path / "port"
    assert port.remembered(f) == 8000
    f.write_text("garbage")
    assert port.remembered(f) == 8000
    f.write_text("8003")
    assert port.remembered(f) == 8003
