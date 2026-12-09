import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agro.engine import downloads

WEIGHTS = b"GGUF" + bytes(range(256)) * 400
IGNORE_RANGE = {"on": False}   # algunos servidores devuelven el archivo entero (200) aunque se pida un trozo


class FakeHub(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/models/org/M-GGUF/tree/main/Q4"):
            body = json.dumps([{"type": "file", "path": "Q4/m-Q4.gguf", "size": len(WEIGHTS),
                                "lfs": {"oid": hashlib.sha256(WEIGHTS).hexdigest()}}]).encode()
        elif self.path.startswith("/api/models/org/M-GGUF/tree/main"):
            listing = [{"type": "file", "path": "mmproj.gguf", "size": 4}, {"type": "file", "path": "x"}]
            body = json.dumps(listing).encode()
        elif self.path.endswith("/Q4/m-Q4.gguf") or self.path.endswith("/mmproj.gguf"):
            data = WEIGHTS if "Q4" in self.path else b"GGUF"
            start = int(self.headers.get("Range", "bytes=0-").split("=")[1].rstrip("-") or 0)
            start = 0 if IGNORE_RANGE["on"] else start
            body = data[start:]
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def hub(monkeypatch, tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(downloads, "HUB", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    yield tmp_path
    server.shutdown()


def wait(name: str) -> dict:
    for _ in range(200):
        item = next(entry for entry in downloads.status() if entry["id"] == name)
        if item["state"] in ("lista", "error"):
            return item
        time.sleep(0.05)
    raise AssertionError("la descarga no terminó")


def test_downloads_resumes_and_verifies(hub) -> None:
    folder = hub / "models" / "M-Q4"
    folder.mkdir(parents=True)
    (folder / "m-Q4.gguf").write_bytes(WEIGHTS[:1000])   # descarga anterior a medias
    downloads.start("org/M-GGUF", "Q4", extra=("mmproj.gguf",))
    item = wait("M-Q4")
    assert item["state"] == "lista", item["detail"]
    assert (folder / "m-Q4.gguf").read_bytes() == WEIGHTS and (folder / "mmproj.gguf").read_bytes() == b"GGUF"


def test_bad_repo_is_refused(hub) -> None:
    with pytest.raises(downloads.DownloadError):
        downloads.start("sin-barra", "Q4")


def test_a_server_that_ignores_range_does_not_duplicate_bytes(hub, monkeypatch) -> None:
    monkeypatch.setitem(IGNORE_RANGE, "on", True)
    folder = hub / "models" / "M-Q4"
    folder.mkdir(parents=True)
    (folder / "m-Q4.gguf").write_bytes(WEIGHTS[:1000])
    downloads.start("org/M-GGUF", "Q4")
    item = wait("M-Q4")
    assert item["state"] == "lista", item["detail"]
    assert (folder / "m-Q4.gguf").read_bytes() == WEIGHTS


@pytest.mark.parametrize(("repo", "folder", "name"), [
    ("org/../x", "Q4", ""), ("org/M", "../Q4", ""), ("org/M", "a/..\\evil", ""), ("org\\x/M", "Q4", ""),
    ("org/M", "/abs", ""), ("org/M", "Q4", "..\\fuera"), ("org/M", "Q4", "C:\\Windows"), ("org/M", "Q4", "a/b")])
def test_paths_cannot_leave_the_models_folder(hub, repo: str, folder: str, name: str) -> None:
    with pytest.raises(downloads.DownloadError):
        downloads.start(repo, folder, dest_name=name)


def test_a_broken_connection_ends_in_error_not_stuck(hub, monkeypatch) -> None:
    import http.client

    def broken(*_args, **_kwargs):
        raise http.client.IncompleteRead(b"")
    monkeypatch.setattr(downloads, "RETRIES", 2)
    monkeypatch.setattr(downloads, "MAX_BACKOFF_S", 0)
    monkeypatch.setattr(downloads, "urlopen", lambda request, timeout: broken() if "resolve" in request.full_url
                        else _real_urlopen(request, timeout=timeout))
    downloads.start("org/M-GGUF", "Q4")
    assert wait("M-Q4")["state"] == "error"


_real_urlopen = downloads.urlopen
