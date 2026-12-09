"""Los programas externos nunca heredan la entrada estándar del servidor (en Windows se bloquearían)."""
import subprocess
import sys

from agro.app import processes


def test_children_get_an_empty_input() -> None:
    done = processes.run([sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))"],
                         capture_output=True, text=True, timeout=20)
    assert done.stdout.strip() == "''"


def test_no_module_launches_programs_on_its_own() -> None:
    from pathlib import Path

    offenders = [path for path in Path("agro").rglob("*.py") if path.name != "processes.py"
                 and ("subprocess.run(" in path.read_text(encoding="utf-8")
                      or "subprocess.Popen(" in path.read_text(encoding="utf-8")
                      or "check_output(" in path.read_text(encoding="utf-8"))]
    assert offenders == []
    assert subprocess.DEVNULL is not None


def test_children_never_inherit_agro_variables(monkeypatch) -> None:
    from agro.app import processes
    monkeypatch.setenv("AGRO_TOKEN", "secreto")
    monkeypatch.setenv("AGRO_DATA_X", "ruta")
    environment = processes.child_environment({"EXTRA": "1"})
    assert "AGRO_TOKEN" not in environment and "AGRO_DATA_X" not in environment and environment["EXTRA"] == "1"
