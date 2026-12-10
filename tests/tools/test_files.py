"""Funciones de archivos y de terminal."""
from pathlib import Path

import pytest

from agro.tools import files, shell
from agro.tools.base import ToolError
from agro.workspace.project import Workspace, WorkspaceError


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("uno\ndos\nTRES\n", encoding="utf-8")
    return Workspace("demo", tmp_path)


def test_read_file_numbers_the_lines(workspace: Workspace) -> None:
    assert "2\tdos" in files.read_file(workspace, {"path": "src/app.py"})


def test_search_text_ignores_case_and_reports_the_line(workspace: Workspace) -> None:
    assert files.search_text(workspace, {"query": "tres"}) == "src/app.py:3: TRES"


def test_find_files_uses_the_pattern(workspace: Workspace) -> None:
    assert files.find_files(workspace, {"pattern": "**/*.py"}) == "src/app.py"


def test_edit_file_requires_a_unique_fragment(workspace: Workspace) -> None:
    files.write_file(workspace, {"path": "doble.txt", "content": "a a"})
    with pytest.raises(ToolError, match="2 veces"):
        files.edit_file(workspace, {"path": "doble.txt", "old_text": "a", "new_text": "b"})


def test_edit_file_changes_only_the_fragment(workspace: Workspace) -> None:
    files.edit_file(workspace, {"path": "src/app.py", "old_text": "dos", "new_text": "2"})
    assert (workspace.root / "src" / "app.py").read_text(encoding="utf-8") == "uno\n2\nTRES\n"


def test_run_command_returns_exit_code_and_output(workspace: Workspace) -> None:
    assert shell.run_command(workspace, {"command": "echo hola"}).splitlines() == ["Código de salida: 0", "hola"]


def test_run_command_stops_at_the_time_limit(workspace: Workspace) -> None:
    with pytest.raises(ToolError, match="límite"):
        shell.run_command(workspace, {"command": "sleep 5", "timeout_s": 1})


@pytest.mark.parametrize("name", [".ENV", ".env.production", ".env.local", ".Git/config", "certs/server.PEM",
                                  "id_rsa", "claves/id_ed25519.pub"])
def test_secret_files_are_protected_in_any_case(workspace: Workspace, name: str) -> None:
    target = workspace.root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("TOKEN=secreto", encoding="utf-8")
    with pytest.raises(WorkspaceError):
        workspace.resolve(name)
    assert "secreto" not in files.search_text(workspace, {"query": "secreto"})
    assert Path(name).parts[0] + "\n" not in files.list_dir(workspace, {}) + "\n"


def test_env_templates_are_still_readable(workspace: Workspace) -> None:
    (workspace.root / ".env.example").write_text("TOKEN=pon-aqui-el-tuyo", encoding="utf-8")
    assert "pon-aqui" in files.read_file(workspace, {"path": ".env.example"})


def test_search_does_not_follow_links_out_of_the_project(workspace: Workspace, tmp_path_factory) -> None:
    outside = tmp_path_factory.mktemp("fuera")
    (outside / "privado.txt").write_text("contraseña del banco", encoding="utf-8")
    try:
        (workspace.root / "atajo").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("este sistema no deja crear enlaces simbólicos")
    assert files.search_text(workspace, {"query": "banco"}) == "Sin coincidencias."


@pytest.mark.parametrize("pattern", ["/etc/*", "C:/Windows/*", "../*", ""])
def test_absolute_or_escaping_patterns_are_refused(workspace: Workspace, pattern: str) -> None:
    with pytest.raises(ToolError):
        files.find_files(workspace, {"pattern": pattern})


def test_a_command_that_times_out_takes_its_children_with_it(workspace: Workspace) -> None:
    import sys
    import time

    if sys.platform == "win32":
        pytest.skip("en Windows se usa taskkill /T; aquí se prueba el grupo de procesos")
    marker = workspace.root / "nieto.txt"
    command = f"(sleep 3; echo vivo > {marker}) & sleep 30"
    with pytest.raises(ToolError, match="límite"):
        shell.run_command(workspace, {"command": command, "timeout_s": 1})
    time.sleep(3.5)
    assert not marker.exists()


@pytest.mark.parametrize("command", [
    "git add -A", "git add .", "cd x; git add -A; git commit -m 'todo'", "git -C repo add --all",
    "git commit -am 'todo'", "git commit -a -m x", "git add -u", 'git add -- .'])
def test_nothing_is_staged_or_committed_all_at_once(workspace: Workspace, command: str) -> None:
    with pytest.raises(ToolError, match="uno a uno"):
        shell.run_command(workspace, {"command": command})


@pytest.mark.parametrize("command", [
    "git add -- src/a.ts tests/a.test.ts", "git commit -m 'arregla a.ts'", "git commit --amend -m x",
    "git status", "git -c core.pager=cat log -1"])
def test_explicit_paths_are_fine(command: str) -> None:
    assert not shell.broad_git(command)
