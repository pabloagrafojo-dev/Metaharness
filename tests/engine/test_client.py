import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agro.engine import client


@pytest.fixture
def server():
    """Servidor que responde, en orden, lo que tenga en la cola: (código, cuerpo)."""
    queue: list[tuple[int, object]] = []
    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - nombre de la librería
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            seen.append(self.path)
            code, body = queue.pop(0)
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Retry-After", "1")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", queue, seen
    httpd.shutdown()


def test_too_many_requests_and_server_hiccups_are_retried(server, monkeypatch) -> None:
    base, queue, seen = server
    waits = []
    monkeypatch.setattr(client.time, "sleep", waits.append)
    queue += [(429, {"error": "despacio"}), (503, {"error": "ocupado"}), (200, {"choices": []})]
    assert client.call(f"{base}/v1/chat/completions", {"x": 1}) == {"choices": []}
    assert len(seen) == 3 and waits == [2, 6]


def test_retries_give_up_and_a_status_check_is_never_retried(server, monkeypatch) -> None:
    base, queue, _ = server
    monkeypatch.setattr(client.time, "sleep", lambda seconds: None)
    queue += [(429, {})] * 3
    with pytest.raises(client.EngineError, match="HTTP 429"):
        client.call(f"{base}/v1/chat/completions", {"x": 1})
    queue += [(400, {"error": "petición mala"})]         # un 400 no se arregla reintentando
    with pytest.raises(client.EngineError, match="HTTP 400"):
        client.call(f"{base}/v1/chat/completions", {"x": 1})
    assert queue == []

def test_an_answer_that_is_not_an_object_is_an_engine_error(server) -> None:
    base, queue, _ = server
    queue += [(200, ["no", "soy", "un", "objeto"])]
    with pytest.raises(client.EngineError, match="no es un objeto"):
        client.call(f"{base}/v1/chat/completions", {"x": 1})


def test_errors_never_show_credentials_from_the_address() -> None:
    with pytest.raises(client.EngineError) as error:
        client.call("http://usuario:secreto@127.0.0.1:9/v1/models", None)
    assert "secreto" not in str(error.value) and "127.0.0.1:9" in str(error.value)
