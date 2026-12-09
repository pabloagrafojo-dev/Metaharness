"""Límites de la carpeta del proyecto."""
from pathlib import Path

import pytest

from agro.workspace.project import Workspace, WorkspaceError


def test_paths_inside_the_project_resolve(tmp_path: Path) -> None:
    assert Workspace("demo", tmp_path).resolve("src/a.py") == tmp_path.resolve() / "src" / "a.py"


@pytest.mark.parametrize("escape", ["../fuera.txt", "/etc/passwd", "src/../../fuera.txt"])
def test_paths_outside_the_project_are_refused(tmp_path: Path, escape: str) -> None:
    with pytest.raises(WorkspaceError, match="fuera"):
        Workspace("demo", tmp_path).resolve(escape)


@pytest.mark.parametrize("protected", [".git/config", ".ssh/id_rsa", ".env"])
def test_protected_paths_are_refused(tmp_path: Path, protected: str) -> None:
    with pytest.raises(WorkspaceError, match="protegida"):
        Workspace("demo", tmp_path).resolve(protected)


@pytest.mark.parametrize("trick", [".git./config", ".env ", "clave.key.", "notas.txt::$DATA", "a.key::$DATA"])
def test_windows_spellings_of_protected_paths_are_refused(tmp_path: Path, trick: str) -> None:
    """NTFS quita puntos y espacios finales y abre flujos alternativos con «:»."""
    with pytest.raises(WorkspaceError, match="protegida"):
        Workspace("demo", tmp_path).resolve(trick)


@pytest.mark.parametrize("inner", ["data/cuadrillas.json", "data", "cerebro/global/x.md"])
def test_agro_internals_are_out_of_reach_even_from_its_own_project(tmp_path: Path, inner: str) -> None:
    """Las pruebas ponen los datos y el cerebro de AGRO dentro de tmp_path, como cuando el proyecto es AGRO."""
    with pytest.raises(WorkspaceError, match="interna"):
        Workspace("AGRO", tmp_path).resolve(inner)
