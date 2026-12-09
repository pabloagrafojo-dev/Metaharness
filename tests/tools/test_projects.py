"""Cada producto en su propio proyecto, nunca dentro de la carpeta de AGRO."""
from pathlib import Path

import pytest

from agro.policy.modes import Risk
from agro.tools.base import ToolError
from agro.tools.projects import TOOLS, new_project
from agro.workspace import registry
from agro.workspace.project import Workspace, current_workspace


@pytest.fixture
def home(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    agro = tmp_path / "agro"
    agro.mkdir()
    monkeypatch.setenv("AGRO_WORKSPACE", str(agro))
    return tmp_path


def test_a_new_product_gets_its_own_active_project(home: Path) -> None:
    target = home / "Desktop" / "tetris"
    told = new_project(Workspace("AGRO", home / "agro"), {"nombre": "Tetris", "carpeta": str(target)})
    assert "creado" in told and (home / "Desktop" / "tetris").is_dir()
    assert current_workspace().name == "Tetris" and Path(current_workspace().root) == (home / "Desktop" / "tetris")
    assert next(tool for tool in TOOLS if tool.name == "proyecto_nuevo").risk is Risk.EXPLICIT


@pytest.mark.parametrize("where", ["agro/tetris", "/tmp/fuera-de-casa", "."])
def test_never_inside_agro_nor_outside_the_user_folder(home: Path, where: str) -> None:
    folder = where if where.startswith("/") else str(home / where)
    with pytest.raises(ToolError):
        new_project(Workspace("AGRO", home / "agro"), {"nombre": "X", "carpeta": folder})
    assert [project.name for project in registry.projects()] == [registry.active().name]
