import asyncio

from packs.dmx import transport as dmx


class FakeSocket:
    def __init__(self) -> None:
        self.sent: list[tuple[bytes, tuple[str, int]]] = []

    def sendto(self, packet: bytes, address: tuple[str, int]) -> None:
        self.sent.append((packet, address))


def test_artnet_hosts_accepts_single_and_list():
    assert dmx.artnet_hosts("10.0.0.5") == ("10.0.0.5",)
    assert dmx.artnet_hosts(" 10.0.0.5 , 127.0.0.1,") == ("10.0.0.5", "127.0.0.1")


def test_send_artnet_reaches_every_host(monkeypatch):
    sock = FakeSocket()
    monkeypatch.setattr(dmx, "_artnet_socket", sock)
    monkeypatch.setattr(dmx, "_artnet_targets", {})
    dmx._buffers.pop(501, None)

    dmx.send_artnet("10.0.0.5, 127.0.0.1", 3, 501, {1: 200})

    assert [addr for _p, addr in sock.sent] == [("10.0.0.5", 6454), ("127.0.0.1", 6454)]
    assert all(p[14] == 3 and p[18] == 200 for p, _a in sock.sent)


def test_artnet_is_resent_periodically_without_change(monkeypatch):
    sock = FakeSocket()
    monkeypatch.setattr(dmx, "_artnet_socket", sock)
    monkeypatch.setattr(dmx, "_artnet_targets", {})
    monkeypatch.setattr(dmx, "ARTNET_RESEND_INTERVAL", 0.02)
    dmx._buffers.pop(502, None)
    dmx.send_artnet("127.0.0.1", 0, 502, {2: 77})
    sock.sent.clear()

    async def run() -> None:
        task = asyncio.create_task(dmx.resend_artnet_forever())
        await asyncio.sleep(0.11)
        task.cancel()

    asyncio.run(run())

    assert len(sock.sent) >= 3
    assert all(p[19] == 77 for p, _a in sock.sent)  # l'état courant, pas un paquet vide
