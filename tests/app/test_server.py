"""Servidor local: archivos de la interfaz, comprobación de origen, errores del motor y rutas del cerebro."""
import contextlib
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from urllib.parse import quote

import pytest

from agro.app import brain_api
from agro.app.server import API_TOKEN, Handler
from agro.brain.pages import new_page
from agro.brain.service import brain_index


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("AGRO_ENGINE_URL", "http://127.0.0.1:9/v1")  # puerto sin servicio: motor apagado
    instance = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=instance.serve_forever, daemon=True).start()
    yield instance
    instance.shutdown()
    instance.server_close()


def call(server, method: str, path: str, body: bytes | None = None, host: str | None = None,
         token: str | None = API_TOKEN) -> tuple[int, bytes]:
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    headers = {"Host": host or f"127.0.0.1:{server.server_port}"}
    if token is not None:
        headers["X-AGRO-Token"] = token
    if body is not None:
        headers["Content-Type"] = "application/json"
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    return response.status, response.read()


def test_serves_the_interface(server) -> None:
    status, body = call(server, "GET", "/")
    assert status == 200 and b"<html" in body.lower()


def test_unknown_paths_are_not_served(server) -> None:
    assert call(server, "GET", "/pyproject.toml")[0] == 404


def test_foreign_host_is_refused(server) -> None:
    assert call(server, "GET", "/", host="evil.example")[0] == 403


def test_engine_down_is_reported(server) -> None:
    status, body = call(server, "GET", "/api/model")
    assert status == 503 and "motor" in json.loads(body)["error"]


def test_invalid_agent_payload_is_a_client_error(server) -> None:
    assert call(server, "POST", "/api/agent/message", body=b'{"text": ""}')[0] == 400


def test_serves_without_a_console(server, monkeypatch) -> None:
    """Con pythonw no hay salida de errores: registrar la petición no puede romper la respuesta."""
    monkeypatch.setattr("sys.stderr", None)
    assert call(server, "GET", "/")[0] == 200


def test_server_stops_when_the_parent_closes_its_pipe(tmp_path) -> None:
    import os
    import socket
    import subprocess
    import sys
    import time
    from pathlib import Path

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    root = Path(__file__).resolve().parents[2]
    environment = {**os.environ, "AGRO_PORT": str(port), "AGRO_DATA": str(tmp_path)}
    child = subprocess.Popen([sys.executable, "-B", "-m", "agro.app.server", "--parent-pipe"], cwd=root,
                             env=environment, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError("el servidor no llegó a escuchar")
        child.stdin.close()
        assert child.wait(timeout=10) == 0
    finally:
        if child.poll() is None:
            child.kill()


def test_brain_graph_search_page_and_pending(server) -> None:
    brain_api.prepare()
    status, body = call(server, "GET", "/api/brain/graph")
    data = json.loads(body)
    assert status == 200 and len(data["nodes"]) > 20 and data["edges"] and data["pending"] == 0

    hits = json.loads(call(server, "GET", "/api/brain/search?q=" + quote("compilar la aplicación"))[1])["hits"]
    assert hits[0]["id"] == "proc-compilar-y-abrir-agro"

    page = json.loads(call(server, "GET", "/api/brain/page?key=global/skill-usar-el-cerebro")[1])
    assert page["title"] == "Usar el cerebro" and "memoria_buscar" in page["body"]
    assert call(server, "GET", "/api/brain/page?key=global/no-existe")[0] == 404

    brain_index().store.save("global", new_page("decision", "Probar propuestas"), author="asistente")
    pending = json.loads(call(server, "GET", "/api/brain/pending")[1])["pending"]
    assert [item["id"] for item in pending] == ["dec-probar-propuestas"]
    answer = {"brain": "global", "id": "dec-probar-propuestas", "accept": True}
    status, body = call(server, "POST", "/api/brain/resolve", body=json.dumps(answer).encode())
    assert status == 200 and json.loads(body)["pending"] == []


def test_project_tree_file_and_changes(server) -> None:
    tree = json.loads(call(server, "GET", "/api/project/tree")[1])
    names = [entry["name"] for entry in tree["entries"]]
    assert "agro" in names and ".git" not in names and "data" not in names
    page = json.loads(call(server, "GET", "/api/project/file?path=AGENTS.md")[1])
    assert page["path"] == "AGENTS.md" and page["text"]
    assert call(server, "GET", "/api/project/file?path=../fuera.txt")[0] == 400
    assert call(server, "GET", "/api/project/file?path=.git/config")[0] == 400
    changes = json.loads(call(server, "GET", "/api/project/changes")[1])
    assert "status" in changes and "diff" in changes


def test_editor_saves_inside_the_project_only(server, tmp_path, monkeypatch) -> None:
    from agro.workspace import registry

    project = tmp_path / "web"
    project.mkdir()
    registry.add(str(project))
    body = json.dumps({"path": "src/app.py", "text": "print('hola')\n", "create": True}).encode()
    assert call(server, "POST", "/api/project/save", body=body)[0] == 200
    assert (project / "src" / "app.py").read_text(encoding="utf-8") == "print('hola')\n"
    assert call(server, "POST", "/api/project/save", body=body)[0] == 400
    outside = json.dumps({"path": "../fuera.txt", "text": "x"}).encode()
    assert call(server, "POST", "/api/project/save", body=outside)[0] == 400
    hits = json.loads(call(server, "GET", "/api/project/search?q=hola")[1])["hits"]
    assert hits == [{"path": "src/app.py", "line": 1, "text": "print('hola')"}]


def test_skills_tools_and_repository(server) -> None:
    brain_api.prepare()
    skills = json.loads(call(server, "GET", "/api/brain/list?tipo=skill")[1])["pages"]
    assert {"Forja ingeniería", "Usar el cerebro"} <= {page["title"] for page in skills}
    tools = json.loads(call(server, "GET", "/api/agent/tools")[1])["tools"]
    assert {"read_file", "memoria_buscar", "git_branches"} <= {tool["name"] for tool in tools}
    repository = json.loads(call(server, "GET", "/api/project/repository")[1])
    assert repository["commits"] and any(branch.startswith("*") for branch in repository["branches"])


def test_engine_settings_are_validated_and_saved(server, tmp_path) -> None:
    from agro.engine import settings as engine_settings

    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    engine_settings.save(engine_settings.EngineSettings(server=str(model), model=str(model), vision=""))
    data = json.loads(call(server, "GET", "/api/settings")[1])
    assert data["engine"]["context"] == engine_settings.DEFAULT_CONTEXT and data["paths"]["cerebro"]
    ok = call(server, "POST", "/api/settings/engine", body=json.dumps({"context": 65536, "threads": 12}).encode())
    assert ok[0] == 200 and engine_settings.load().context == 65536 and engine_settings.load().threads == 12
    assert call(server, "POST", "/api/settings/engine", body=b'{"context": 10}')[0] == 400
    assert call(server, "POST", "/api/settings/engine", body=b'{"model": "C:/no/existe.gguf"}')[0] == 400


def test_notices_gather_doubts_and_proposals(server, tmp_path, monkeypatch) -> None:
    from agro.brain import doubts
    from agro.brain.service import project_of
    from agro.workspace.project import current_workspace

    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    store = brain_index().store
    doubts.add(store, project_of(current_workspace().name), "¿Qué licencia?", "", "")
    store.propose(project_of(current_workspace().name), new_page("decision", "Usar SQLite"), "hermes")
    status, body = call(server, "GET", "/api/notices")
    texts = [item["text"] for item in json.loads(body)["notices"]]
    assert status == 200 and texts == ["Duda de AGRO: ¿Qué licencia?", "Propuesta para el cerebro: Usar SQLite"]


def test_speech_text_route(server) -> None:
    status, body = call(server, "POST", "/api/voice/speech", json.dumps({"text": "Vale. Son 3 GB."}).encode())
    assert status == 200 and json.loads(body)["chunks"] == ["Vale. Son tres gigas."]


def test_user_commits_from_the_repository_view(server, tmp_path, monkeypatch) -> None:
    import subprocess

    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    for command in (["init", "-q"], ["config", "user.email", "p@x"], ["config", "user.name", "El usuario"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    (tmp_path / "nota.txt").write_text("hola\n", encoding="utf-8")
    status, body = call(server, "POST", "/api/project/commit", json.dumps({"message": "Primera nota"}).encode())
    assert status == 200 and json.loads(body)["commits"][0]["message"] == "Primera nota"
    assert call(server, "POST", "/api/project/commit", json.dumps({"message": ""}).encode())[0] == 400


def test_interface_scripts_are_served_as_javascript(server) -> None:
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.request("GET", "/js/01-base.js", headers={"Host": f"127.0.0.1:{server.server_port}"})
    response = connection.getresponse()
    assert response.status == 200 and response.getheader("Content-Type").startswith("text/javascript")
    assert b"'use strict'" in response.read()
    assert call(server, "GET", "/js/../agro/app/server.py")[0] == 404


@pytest.mark.parametrize("token", [None, "", "otro-token"])
def test_the_api_needs_the_session_token(server, token) -> None:
    assert call(server, "GET", "/api/flows", token=token)[0] == 403
    assert call(server, "POST", "/api/workspaces/add", body=b'{"root": "C:/"}', token=token)[0] == 403


def test_the_interface_itself_loads_without_token_and_with_a_strict_policy(server) -> None:
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.request("GET", "/", headers={"Host": f"127.0.0.1:{server.server_port}"})
    response = connection.getresponse()
    assert response.status == 200 and "script-src 'self'" in response.getheader("Content-Security-Policy")


def test_body_errors_are_json(server) -> None:
    status, body = call(server, "POST", "/api/agent/stop?x=1", body=b"[]")
    assert status == 400 and "error" in json.loads(body)
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.request("POST", "/api/agent/stop", body=b"{}", headers={
        "Host": f"127.0.0.1:{server.server_port}", "X-AGRO-Token": API_TOKEN, "Content-Type": "application/json",
        "Content-Length": "mucho"})
    response = connection.getresponse()
    assert response.status == 400 and "error" in json.loads(response.read())


def test_rejected_posts_answer_instead_of_resetting(server) -> None:
    """Un POST rechazado antes de leer su cuerpo recibe su JSON (en Windows, sin drenar llegaba un RST)."""
    for path, kind, status in (("/api/no-existe", "application/json", 404),
                               ("/api/agent/stop", "text/plain", 415)):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        connection.request("POST", path, body=b'{"x": "' + b"y" * 50_000 + b'"}', headers={
            "Host": f"127.0.0.1:{server.server_port}", "X-AGRO-Token": API_TOKEN, "Content-Type": kind})
        response = connection.getresponse()
        assert response.status == status and "error" in json.loads(response.read())
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.request("POST", "/api/agent/stop", body=b"", headers={
        "Host": f"127.0.0.1:{server.server_port}", "X-AGRO-Token": API_TOKEN, "Content-Type": "application/json"})
    assert connection.getresponse().status == 400      # sin cuerpo: 400, no 413


def test_messages_with_images_fit_but_other_routes_stay_small(server) -> None:
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.putrequest("POST", "/api/agent/stop", skip_host=True)
    for name, value in (("Host", f"127.0.0.1:{server.server_port}"), ("X-AGRO-Token", API_TOKEN),
                        ("Content-Type", "application/json"), ("Content-Length", "3000000")):
        connection.putheader(name, value)
    connection.endheaders()
    assert connection.getresponse().status == 413      # se rechaza sin leer el cuerpo
    padded = b'{"text": "", "pad": "' + b"x" * 3_000_000 + b'"}'
    assert call(server, "POST", "/api/agent/message", body=padded)[0] == 400


def test_atomic_writes_never_leave_a_half_file(tmp_path) -> None:
    import json

    from agro.app import atomic

    path = tmp_path / "datos.json"
    atomic.write_json(path, {"a": 1})

    class Broken:
        pass
    with contextlib.suppress(TypeError):
        atomic.write_json(path, {"b": Broken()})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 1}
    assert [item.name for item in tmp_path.iterdir()] == ["datos.json"]       # sin temporales sueltos


def test_project_tree_skips_links_that_leave_the_project_and_keeps_full_hashes(tmp_path, monkeypatch) -> None:
    import os
    import subprocess

    from agro.app import project_api

    root = tmp_path / "proyecto"
    root.mkdir()
    (root / "a.txt").write_text("x", encoding="utf-8")
    outside = tmp_path / "fuera"
    outside.mkdir()
    with contextlib.suppress(OSError):          # Windows sin permiso de enlaces: no hay nada que probar ahí
        os.symlink(outside, root / "enlace", target_is_directory=True)
    monkeypatch.setenv("AGRO_WORKSPACE", str(root))
    names = [entry["name"] for entry in project_api.tree({})["entries"]]
    assert names == ["a.txt"]
    for command in (["init", "-q"], ["config", "user.email", "a@b"], ["config", "user.name", "A"],
                    ["add", "a.txt"], ["commit", "-qm", "uno dos"]):
        subprocess.run(["git", *command], cwd=root, capture_output=True, check=True)
    commit = project_api.repository({})["commits"][0]
    assert commit["message"] == "uno dos" and len(commit["hash"]) >= 7 and " " not in commit["hash"]


def test_administrative_changes_are_audited_without_secrets(server) -> None:
    from agro.policy import audit

    body = json.dumps({"name": "Codex", "allowed": True}).encode()
    assert call(server, "POST", "/api/crews/authorize", body=body)[0] == 200
    body = json.dumps({"name": "malo", "baseUrl": "http://x", "model": "m", "key": "sk-secreto-123456789"}).encode()
    call(server, "POST", "/api/providers/save", body=body)
    entries = audit.recent()
    authorized = next(entry for entry in entries if entry["function"] == "crews/authorize")
    assert "Codex" in authorized["target"] and "autoriza" in authorized["target"] and authorized["result"] == "hecho"
    provider = next(entry for entry in entries if entry["function"] == "providers/save")
    assert provider["result"].startswith("error") and "sk-secreto" not in json.dumps(entries)


def test_hello_says_which_process_answers(server) -> None:
    import os
    status, body = call(server, "GET", "/hola")
    assert status == 200 and json.loads(body) == {"app": "AGRO", "pid": os.getpid()}
