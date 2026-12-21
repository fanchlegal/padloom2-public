import socket

from packs.osc import transport as osc


def test_send_over_real_udp_loopback():
    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", 0))
    recv.settimeout(2)
    port = recv.getsockname()[1]
    try:
        osc.send("127.0.0.1", port, "/cue/1", [1.0, "go"])
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet.startswith(b"/cue/1\x00\x00")
    assert b",fs" in packet[:16]
