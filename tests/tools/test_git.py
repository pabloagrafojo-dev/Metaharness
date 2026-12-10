import subprocess
from pathlib import Path

import pytest

from agro.tools import git
from agro.tools.base import ToolError
from agro.workspace.project import Workspace, WorkspaceError


@pytest.fixture
def repo(tmp_path: Path) -> Workspace:
    for command in (["init", "-q"], ["config", "user.email", "a@b.c"], ["config", "user.name", "Prueba"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    return Workspace("repo", tmp_path)


def test_commit_only_the_given_paths(repo: Workspace) -> None:
    (repo.root / "a.txt").write_text("a", encoding="utf-8")
    (repo.root / "b.txt").write_text("b", encoding="utf-8")
    summary = git.git_commit(repo, {"message": "Añade a", "paths": ["a.txt"]})
    assert "Añade a" in summary and "a.txt" in summary
    assert "?? b.txt" in git.git_status(repo, {})


def test_commit_needs_a_message_and_stays_inside_the_project(repo: Workspace) -> None:
    with pytest.raises(ToolError):
        git.git_commit(repo, {"message": " "})
    with pytest.raises(ToolError, match="qué archivos"):
        git.git_commit(repo, {"message": "Todo de golpe"})
    with pytest.raises(WorkspaceError):
        git.git_commit(repo, {"message": "x", "paths": ["../fuera.txt"]})


def test_paths_commit_leaves_what_was_already_staged_out(repo: Workspace) -> None:
    (repo.root / "a.txt").write_text("a", encoding="utf-8")
    (repo.root / "otro.txt").write_text("preparado antes", encoding="utf-8")
    subprocess.run(["git", "add", "otro.txt"], cwd=repo.root, check=True)
    git.git_commit(repo, {"message": "Solo a", "paths": ["a.txt"]})
    committed = subprocess.run(["git", "show", "--name-only", "--format="], cwd=repo.root, capture_output=True,
                               text=True, check=True).stdout.split()
    assert committed == ["a.txt"]


def test_a_commit_never_includes_secret_files_even_when_named(repo: Workspace) -> None:
    (repo.root / "codigo.py").write_text("x = 1", encoding="utf-8")
    (repo.root / ".ENV").write_text("TOKEN=secreto", encoding="utf-8")
    (repo.root / "certs").mkdir()
    (repo.root / "certs" / "server.key").write_text("clave", encoding="utf-8")
    with pytest.raises(WorkspaceError):
        git.git_commit(repo, {"message": "Todo", "paths": ["codigo.py", ".ENV"]})
    git.git_commit(repo, {"message": "Todo", "paths": ["codigo.py", "certs"]})
    committed = subprocess.run(["git", "show", "--name-only", "--format="], cwd=repo.root, capture_output=True,
                               text=True, check=True).stdout.split()
    assert committed == ["codigo.py"]


def test_diff_paths_stay_inside_the_project(repo: Workspace) -> None:
    with pytest.raises(WorkspaceError):
        git.git_diff(repo, {"path": "../../etc/passwd"})
