"""Le contenu d'un *Appel HTTP* : ce qui part vraiment, relu par un petit serveur local."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from blocks.engine import run_flow


@pytest.fixture
def server():
    received: list[tuple[str, str | None, bytes]] = []

    class Handler(BaseHTTPRequestHandler):
        def _reply(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            received.append((self.command, self.headers.get("Content-Type"), body))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST = do_PUT = do_DELETE = _reply

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/", received
    httpd.shutdown()
    httpd.server_close()


async def call(db_session, url: str, ctx: dict | None = None, method: str = "PUT", **data):
    graph = {
        "nodes": [
            {"id": "t", "type": "trigger"},
            {"id": "h", "type": "http_call", "data": {"method": method, "url": url, **data}},
        ],
        "edges": [{"id": "e", "source": "t", "target": "h"}],
    }
    log = await run_flow(graph, ctx or {}, db_session)
    assert log.steps[0].error is None
    return log.steps[0].handle, log.context


@pytest.mark.parametrize("data", [{}, {"json_body": None}, {"json_body": ""}, {"json_body": " \n"}])
@pytest.mark.parametrize("method", ["GET", "POST"])
async def test_empty_sends_no_body(db_session, server, method, data):
    url, received = server
    handle, _ = await call(db_session, url, method=method, **data)
    assert handle == "success"
    assert received == [(method, None, b"")]


@pytest.mark.parametrize(
    "body", ['{"on": true}', '\n{\n  "on": true\n}\n', {"on": True}], ids=["texte", "lignes", "objet"]
)
async def test_text_and_stored_object_send_the_same(db_session, server, body):
    url, received = server
    handle, _ = await call(db_session, url, json_body=body)
    assert handle == "success"
    assert received == [("PUT", "application/json", b'{"on":true}')]


async def test_stored_empty_object_is_still_sent(db_session, server):
    url, received = server
    await call(db_session, url, json_body={})
    assert received[0][2] == b"{}"


async def test_get_sends_the_body_too(db_session, server):
    url, received = server
    await call(db_session, url, method="GET", json_body='{"on": true}')
    assert received == [("GET", "application/json", b'{"on":true}')]


@pytest.mark.parametrize(
    ("body", "where"),
    [("{on: true}", "ligne 1, colonne 2"), ('{\n  "on": True\n}', "ligne 2, colonne 9")],
)
async def test_malformed_text_sends_nothing_and_says_where(db_session, server, body, where):
    url, received = server
    handle, ctx = await call(db_session, url, json_body=body)
    assert handle == "error"
    assert "mal écrit" in ctx["http_error"] and where in ctx["http_error"]
    assert received == []


async def test_not_a_json_number_goes_out_by_error(db_session, server):
    url, received = server
    handle, ctx = await call(db_session, url, json_body='{"bri": NaN}')
    assert handle == "error" and ctx["http_error"]
    assert received == []


@pytest.mark.parametrize("as_text", [True, False])
async def test_context_values_at_any_depth(db_session, server, as_text):
    url, received = server
    body = {"bri": "$v", "xy": ["$x", 1], "seg": {"t": 'dit "$v"', "key": "$ecret", "v": "v"}}
    await call(
        db_session, url, {"v": 0.5, "x": 'a"b'}, json_body=json.dumps(body) if as_text else body
    )
    assert json.loads(received[0][2]) == {
        "bri": 0.5,
        "xy": ['a"b', 1],
        "seg": {"t": 'dit "$v"', "key": "$ecret", "v": "v"},
    }
