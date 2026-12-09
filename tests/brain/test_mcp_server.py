import json
import subprocess
import sys
from pathlib import Path

import pytest

from agro.brain import mcp_server
from agro.brain.pages import new_page
from agro.brain.service import brain_index, project_of
from agro.brain.store import BrainStore

ROOT = Path(__file__).resolve().parents[2]


def talk(messages: list[dict], env: dict) -> list[dict]:
    lines = "\n".join(json.dumps(message) for message in messages) + "\n"
    done = subprocess.run([sys.executable, "-m", "agro.brain.mcp_server"], input=lines, capture_output=True,
                          text=True, cwd=ROOT, env=env, timeout=60, check=True)
    return [json.loads(line) for line in done.stdout.splitlines()]


def test_mcp_lists_searches_and_only_proposes(tmp_path: Path, monkeypatch) -> None:
    import os

    env = {**os.environ, "AGRO_MCP_AUTOR": "claude-code", "AGRO_PROYECTO": "Web"}
    replies = talk([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "brain_propose", "arguments": {
            "tipo": "concepto", "titulo": "Caché de sesiones", "contenido": "Se guarda en Redis."}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "brain_search",
                                                                       "arguments": {"consulta": "redis"}}},
    ], env)
    assert [reply["id"] for reply in replies] == [1, 2, 3, 4]
    assert {tool["name"] for tool in replies[1]["result"]["tools"]} == {"brain_search", "brain_read", "brain_propose"}
    assert "Propuesta" in replies[2]["result"]["content"][0]["text"]
    assert replies[3]["result"]["content"][0]["text"] == "Sin resultados."   # una propuesta aún no es cerebro
    store = BrainStore(Path(os.environ["AGRO_BRAIN"]))
    assert [(brain, page.author) for brain, page in store.pending()] == [(project_of("Web"), "claude-code")]
    assert brain_index().store.root == store.root


@pytest.mark.parametrize("message", [[], None, "texto", {"id": 1, "method": "ping"},
                                     {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": []}])
def test_malformed_requests_get_an_error_instead_of_killing_the_server(message) -> None:
    reply = mcp_server.handle(message)
    assert reply["error"]["code"] in (-32600, -32602)


def test_bad_arguments_are_a_tool_error() -> None:
    reply = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                               "params": {"name": "brain_read", "arguments": ["x"]}})
    assert reply["result"]["isError"] is True


def test_pages_of_other_projects_are_not_readable(monkeypatch) -> None:
    from agro.brain.service import brain_index
    from agro.brain.store import project_brain

    brain_index().store.write(project_brain("otro"), new_page("concepto", "Secreto de otro"), "usuario")
    monkeypatch.setenv("AGRO_PROYECTO", "este")
    assert "No existe" in mcp_server.tool_read({"id": "proyectos/otro/con-secreto-de-otro"})
