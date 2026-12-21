import time
import socket

from packs.dmx import transport as dmx


def test_build_artnet_packet_layout():
    data = bytes([10, 20, 30])
    packet = dmx.build_artnet_packet(universe=5, data=data)

    assert packet[:8] == b"Art-Net\x00"
    assert packet[8:10] == bytes([0x00, 0x50])  # OpCode ArtDMX
    assert packet[10:12] == bytes([0, 14])  # ProtVer
    assert packet[14] == 5  # SubUni
    assert packet[15] == 0  # Net
    assert packet[16:18] == bytes([0, 3])  # Length big-endian
    assert packet[18:] == data


def test_set_channels_merges_across_calls():
    dmx._buffers.pop(42, None)
    dmx.set_channels(42, {1: 100})
    dmx.set_channels(42, {2: 200})

    buffer = dmx._buffers[42]
    assert buffer[0] == 100
    assert buffer[1] == 200


def test_set_channels_clamps_out_of_range_values():
    dmx._buffers.pop(43, None)
    dmx.set_channels(43, {1: 999, 2: -10})

    buffer = dmx._buffers[43]
    assert buffer[0] == 255
    assert buffer[1] == 0


def test_send_artnet_over_real_udp_loopback():
    recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv.bind(("127.0.0.1", dmx.ARTNET_PORT))
    recv.settimeout(2)
    try:
        dmx.send_artnet("127.0.0.1", 0, 777, {1: 255, 3: 64})
        packet, _addr = recv.recvfrom(1024)
    finally:
        recv.close()

    assert packet[:8] == b"Art-Net\x00"
    assert packet[18] == 255  # canal 1 (offset 0 dans les données)
    assert packet[20] == 64  # canal 3 (offset 2)


def test_build_enttec_pro_packet_layout():
    data = bytes([1, 2, 3])
    packet = dmx.build_enttec_pro_packet(data)

    assert packet[0] == 0x7E
    assert packet[1] == 0x06
    length = packet[2] | (packet[3] << 8)
    assert length == len(data) + 1
    assert packet[4] == 0x00  # start-code DMX512
    assert packet[5:8] == data
    assert packet[-1] == 0xE7


def test_send_usb_throttles_rapid_calls(monkeypatch):
    written = []

    class FakeSerial:
        def write(self, data):
            written.append(data)

    monkeypatch.setattr(dmx, "_get_serial", lambda port, baudrate=250000: FakeSerial())
    dmx._last_usb_sent.pop(9001, None)
    dmx._buffers.pop(9001, None)

    dmx.send_usb("/dev/fake", 9001, {1: 255})
    dmx.send_usb("/dev/fake", 9001, {1: 128})  # immédiat -> throttled

    assert len(written) == 1
    time.sleep(dmx.USB_MIN_INTERVAL + 0.05)  # ... mais la dernière valeur part quand même
    assert len(written) == 2
    assert written[-1][5] == 128


def test_send_usb_reopens_and_retries_after_a_stale_connection(monkeypatch):
    """BUG-039 : un débranchement/rebranchement physique laisse une connexion en cache dont
    `is_open` reste vrai mais dont l'écriture échoue — `send_usb` doit la jeter et retenter avec
    une neuve plutôt que rester muet jusqu'au redémarrage du serveur."""
    dmx._serial_connections.pop("/dev/fake-stale", None)
    dmx._last_usb_sent.pop(9002, None)
    dmx._buffers.pop(9002, None)

    created = []

    class FakeSerial:
        def __init__(self, port, baudrate=250000, timeout=1):
            self.is_open = True
            self.writes = []
            self.index = len(created)
            created.append(self)

        def write(self, data):
            if self.index == 0:
                raise OSError(6, "Device not configured")
            self.writes.append(data)

        def close(self):
            self.is_open = False

    monkeypatch.setattr("serial.Serial", FakeSerial)

    dmx.send_usb("/dev/fake-stale", 9002, {1: 255})

    assert len(created) == 2  # l'ancienne connexion jetée, une neuve ouverte
    assert created[0].is_open is False  # fermée par _discard_serial
    assert created[1].writes  # la neuve a bien reçu l'écriture, le fader n'est pas resté muet
