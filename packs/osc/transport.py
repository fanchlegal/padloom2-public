"""Envoi OSC (UDP), via python-osc — même librairie que padloom v1."""

from pythonosc.udp_client import SimpleUDPClient

_clients: dict[tuple[str, int], SimpleUDPClient] = {}


def _get_client(host: str, port: int) -> SimpleUDPClient:
    key = (host, port)
    if key not in _clients:
        _clients[key] = SimpleUDPClient(host, port)
    return _clients[key]


def send(host: str, port: int, address: str, args: list) -> None:
    client = _get_client(host, port)
    client.send_message(address, args)
