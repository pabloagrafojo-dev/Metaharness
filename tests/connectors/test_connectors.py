import sys
from pathlib import Path

import pytest

from agro.connectors import registry as connectors
from agro.policy.modes import Risk
from agro.tools import registry
from agro.tools.base import ToolError
from agro.workspace.project import Workspace

FAKE = str(Path(__file__).with_name("fake_server.py"))


@pytest.fixture(autouse=True)
def clean():
    yield
    connectors.disconnect()


def test_connector_tools_join_the_catalogue_as_external(tmp_path: Path) -> None:
    connectors.save({"name": "eco", "command": sys.executable, "args": [FAKE], "env": {"SUFIJO": "!"}})
    tool = registry.get("eco__eco")
    assert tool.risk is Risk.EXTERNAL and tool.description.startswith("[Conector eco]")
    assert tool.run(Workspace("P", tmp_path), {"texto": "hola"}) == "hola!"
    with pytest.raises(ToolError, match="roto"):
        registry.get("eco__falla").run(Workspace("P", tmp_path), {})
    assert "SUFIJO" in connectors.configured()[0]["env"]
    assert "!" not in (Path(connectors._path()).read_text(encoding="utf-8"))   # el secreto no va al archivo
    assert connectors.overview()[0]["state"] == "conectado"


def test_a_broken_connector_is_reported_without_breaking_the_catalogue() -> None:
    connectors.save({"name": "roto", "command": "programa-que-no-existe-agro", "args": []})
    assert any(schema["function"]["name"] == "read_file" for schema in registry.schemas())
    assert connectors.overview()[0]["state"] == "error"
    connectors.remove("roto")
    assert connectors.configured() == []


@pytest.mark.parametrize("variable", ["PATH", "PythonPath", "COMSPEC", "AGRO_DATA", "NODE_OPTIONS", "MAL NOMBRE",
                                      "1ABC", "A=B"])
def test_connectors_cannot_set_variables_that_change_what_runs(variable: str) -> None:
    with pytest.raises(ValueError, match="variable"):
        connectors.save({"name": "eco", "command": sys.executable, "args": [FAKE], "env": {variable: "x"}})


def test_connector_children_do_not_inherit_agro_secrets(monkeypatch) -> None:
    from agro.connectors import mcp_client

    monkeypatch.setenv("AGRO_SECRETO_DE_PRUEBA", "no-pasa")
    monkeypatch.setenv("PATH", "/usr/bin")
    inherited = mcp_client._system_environment()
    assert "AGRO_SECRETO_DE_PRUEBA" not in inherited and inherited["PATH"] == "/usr/bin"


def test_a_connector_that_dies_mid_call_answers_at_once() -> None:
    import time

    from agro.connectors.mcp_client import McpError, McpServer

    server = McpServer(sys.executable, [FAKE])
    server.start()
    began = time.monotonic()
    with pytest.raises(McpError, match="se cerró"):
        server.call("muere", {})
    assert time.monotonic() - began < 10
    server.stop()
