from pathlib import Path

from agro.flows import runner, store, templates
from agro.workspace.project import Workspace


def test_every_template_saves_and_uses_only_supported_blocks(tmp_path: Path) -> None:
    workspace = Workspace("P", tmp_path)
    for template in templates.overview():
        flow = templates.create(workspace, template["id"])
        assert runner.unsupported(flow) == []
        assert store.read(workspace, flow["id"])["goal"] == template["goal"]


def test_copying_a_template_twice_never_overwrites(tmp_path: Path) -> None:
    workspace = Workspace("P", tmp_path)
    first = templates.create(workspace, "cambio-rapido")
    second = templates.create(workspace, "cambio-rapido")
    assert (first["name"], second["name"]) == ("Cambio rápido", "Cambio rápido 2")
    assert second["version"] == 1


def test_software_factory_reviews_with_two_different_crews(tmp_path: Path) -> None:
    flow = templates.create(Workspace("P", tmp_path), "fabrica-de-software")
    executors = {step["id"]: step["executor"] for step in flow["steps"]}
    assert executors["revisar-a"] == "Claude Code" and executors["revisar-b"] == "Codex"
    assert all(step["fresh"] for step in flow["steps"] if step["id"].startswith("revisar"))
