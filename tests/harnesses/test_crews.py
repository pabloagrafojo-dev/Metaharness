import json
import os
import stat
import sys
from pathlib import Path

import pytest

from agro.harnesses import crews
from agro.policy.modes import Mode

FAKE = """#!{python}
import sys
args = sys.argv[1:]
if "--help" in args:
    print("{help}")
    sys.exit(0)
task = sys.stdin.read()
print("args:", " ".join(args))
print("encargo:", task)
sys.exit(3 if "FALLA" in task else 0)
"""


@pytest.fixture
def fake_claude(tmp_path: Path, monkeypatch):
    def install(help_text: str) -> Path:
        tool = tmp_path / "bin" / "claude"
        tool.parent.mkdir(exist_ok=True)
        if os.name == "nt":     # en Windows, un .cmd que llama al guion con este Python (el encargo va por stdin)
            script = tool.with_suffix(".py")
            script.write_text(FAKE.format(python=sys.executable, help=help_text), encoding="utf-8")
            tool = tool.with_suffix(".cmd")
            tool.write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
        else:
            tool.write_text(FAKE.format(python=sys.executable, help=help_text), encoding="utf-8")
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        monkeypatch.setenv("PATH", f"{tool.parent}{os.pathsep}{os.environ['PATH']}")
        return tool
    return install


def test_compatible_crew_runs_the_task_with_matching_permissions(fake_claude, tmp_path: Path) -> None:
    fake_claude("-p --output-format --permission-mode --mcp-config --strict-mcp-config")
    report = crews.inspect(crews.CREWS["Claude Code"])
    assert report["installed"] and report["compatible"] and not report["authorized"]
    with pytest.raises(crews.CrewError):
        crews.delegate("Claude Code", "revisa", Mode.ASK, tmp_path, 30)
    crews.set_authorized("Claude Code", True)
    output = crews.delegate("Claude Code", "Arregla la prueba rota", Mode.ACCEPT_EDITS, tmp_path, 30)
    assert "--permission-mode acceptEdits" in output and "encargo: Encargo de AGRO" in output
    assert output.rstrip().endswith("--- Encargo ---\nArregla la prueba rota")


def test_a_version_without_the_needed_options_is_not_used(fake_claude, tmp_path: Path) -> None:
    fake_claude("--print-mode --output-format")
    report = crews.inspect(crews.CREWS["Claude Code"])
    assert not report["compatible"] and set(report["missing"]) == {"-p", "--permission-mode", "--mcp-config",
                                                                  "--strict-mcp-config"}
    crews.set_authorized("Claude Code", True)
    with pytest.raises(crews.CrewError, match="no tiene estas opciones"):
        crews.delegate("Claude Code", "x", Mode.ASK, tmp_path, 30)


def test_unknown_crews_cannot_be_authorized() -> None:
    with pytest.raises(crews.CrewError):
        crews.set_authorized("Desconocida", True)


def test_legacy_process_success_does_not_count_as_verified_quality() -> None:
    from agro.app import atomic
    path = crews._state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, {"Claude Code": {"encargos": 7, "bien": 7}})
    assert crews._figures("Claude Code")["good"] == 0
    assert crews._figures("Claude Code")["failed"] == 0


def test_opencode_is_available_for_minor_work_but_not_demanding_tasks(monkeypatch) -> None:
    _ready(monkeypatch, "OpenCode")
    assert "OpenCode" in crews.candidates("investigar", Mode.AUTO, project="")
    assert "OpenCode" not in crews.candidates("investigar", Mode.AUTO, demanding=True, project="")


def test_a_crew_that_fails_is_reported_as_a_failure(fake_claude, tmp_path: Path) -> None:
    fake_claude("-p --output-format --permission-mode --mcp-config --strict-mcp-config")
    crews.set_authorized("Claude Code", True)
    with pytest.raises(crews.CrewError, match="falló .código 3"):
        crews.delegate("Claude Code", "FALLA a propósito", Mode.ACCEPT_EDITS, tmp_path, 30)


def test_codex_gets_the_task_on_standard_input_never_as_an_argument() -> None:
    arguments, stdin = crews.CREWS["Codex"].build("codex.cmd", "borra & calc.exe\nsegunda línea", Mode.ASK)
    assert arguments[-1] == "-" and stdin == "borra & calc.exe\nsegunda línea"
    assert not any("calc" in argument for argument in arguments)


def test_hermes_is_never_sent_work_in_read_only_mode(tmp_path: Path, monkeypatch) -> None:
    crews.set_authorized("Hermes", True)
    monkeypatch.setattr(crews, "inspect", lambda crew, mode: {"installed": True, "compatible": True, "path": "h"})
    with pytest.raises(crews.CrewError, match="solo lectura"):
        crews.delegate("Hermes", "mira", Mode.READ_ONLY, tmp_path, 30)


def _ready(monkeypatch, *names: str) -> None:
    """Todas instaladas y compatibles; autorizadas solo las nombradas."""
    for name in names:
        crews.set_authorized(name, True)
    monkeypatch.setattr(crews, "inspect", lambda crew, mode=Mode.AUTO: {"installed": True, "compatible": True,
                                                                         "path": f"/bin/{crew.name}"})


def test_the_reference_order_decides_with_agro_in_it_and_each_project_can_change_it(monkeypatch) -> None:
    _ready(monkeypatch, "Claude Code", "Codex", "Hermes", "Antigravity")
    assert crews.candidates("programar", Mode.ACCEPT_EDITS, project="") == [
        "Claude Code", "AGRO", "Antigravity", "Hermes", "Codex"]   # referencia; detrás, la más barata primero
    assert crews.candidates("revisar", Mode.READ_ONLY, project="")[:2] == ["Antigravity", "Codex"]
    assert "Hermes" not in crews.candidates("programar", Mode.READ_ONLY, project="")   # siempre escribe
    assert crews.candidates("investigar", Mode.ASK, project="") == ["AGRO", "Antigravity"]  # OpenCode sin autorizar

    from agro.brain.pages import new_page
    from agro.brain.service import brain_index, project_of
    page = new_page("proceso", "Reparto del proyecto", body="## Orden de preferencia\n- programar: AGRO, Codex\n")
    brain_index().store.write(project_of("Juego"), page, "usuario")
    assert crews.candidates("programar", Mode.ACCEPT_EDITS, project="Juego")[:2] == ["AGRO", "Codex"]
    assert crews.candidates("programar", Mode.ACCEPT_EDITS, project="Otro")[0] == "Claude Code"


def test_a_crew_out_of_credit_rests_and_its_work_goes_to_the_next(tmp_path: Path, monkeypatch) -> None:
    calls = []

    def fake_run(arguments, *_, **kwargs):
        calls.append(arguments[0])
        exhausted = arguments[0].endswith("Antigravity")
        return crews.processes.subprocess.CompletedProcess(
            arguments, 1 if exhausted else 0, "RESOURCE_EXHAUSTED: quota" if exhausted else "hecho", "")
    _ready(monkeypatch, "Antigravity", "Codex")
    monkeypatch.setattr(crews.processes, "run", fake_run)
    monkeypatch.setattr(crews.processes, "run_tree", fake_run)
    who, report = crews.delegate_best("revisa", Mode.READ_ONLY, tmp_path, 30, specialty="revisar", demanding=True)
    assert who == "Codex" and "sin crédito" in report and calls == ["/bin/Antigravity", "/bin/Codex"]
    assert crews.resting_until("Antigravity") and not crews.resting_until("Codex")
    assert "Antigravity" not in crews.candidates("revisar", Mode.READ_ONLY, project="")
    with pytest.raises(crews.CrewExhausted):
        crews.delegate("Antigravity", "otra", Mode.READ_ONLY, tmp_path, 30)
    assert calls[-1] == "/bin/Codex"         # no se llegó a lanzar


def test_when_the_others_run_out_the_work_falls_to_agro(tmp_path: Path, monkeypatch) -> None:
    _ready(monkeypatch, "Claude Code")
    done = crews.processes.subprocess.CompletedProcess
    monkeypatch.setattr(crews.processes, "run_tree", lambda arguments, *_, **kwargs: done(
        arguments, 1, "", "Error: 429 Too Many Requests"))
    with pytest.raises(crews.LocalTurn, match="te toca a ti"):
        crews.delegate_best("planifica", Mode.ASK, tmp_path, 30, specialty="planificar", demanding=True)
    with pytest.raises(crews.NobodyAvailable, match="sigue tú en local"):      # para revisar, AGRO no cuenta
        crews.delegate_best("revisa", Mode.READ_ONLY, tmp_path, 30, specialty="revisar")


def test_a_normal_failure_is_not_passed_to_another_crew(tmp_path: Path, monkeypatch) -> None:
    _ready(monkeypatch, "Claude Code", "Codex")
    done = crews.processes.subprocess.CompletedProcess
    monkeypatch.setattr(crews.processes, "run_tree", lambda arguments, *_, **kwargs: done(
        arguments, 2, "", "SyntaxError en la prueba"))
    with pytest.raises(crews.CrewError, match="falló") as error:
        crews.delegate_best("arregla", Mode.ASK, tmp_path, 30, specialty="programar")
    assert not isinstance(error.value, crews.CrewExhausted)
    assert crews._figures("Hermes")["tasks"] == 0
    assert sum(crews._figures(name)["failed"] for name in crews.CREWS) == 1


def test_tasks_passed_as_arguments_never_go_through_cmd(tmp_path: Path, monkeypatch) -> None:
    crews.set_authorized("OpenCode", True)
    monkeypatch.setattr(crews, "inspect", lambda crew, mode=Mode.AUTO: {"installed": True, "compatible": True,
                                                                         "path": "C:/npm/opencode.cmd"})
    with pytest.raises(crews.CrewError, match="guion de cmd"):
        crews.delegate("OpenCode", "busca & calc.exe", Mode.ASK, tmp_path, 30)
    arguments, stdin = crews.CREWS["OpenCode"].build("opencode.exe", "busca", Mode.READ_ONLY)
    assert arguments[:2] == ["opencode.exe", "run"] and arguments[-3:] == ["--agent", "plan", "busca"] and stdin is None
    assert crews.OPENCODE_MODEL in arguments and crews.OPENCODE_MODEL.endswith("-free")
    arguments, _ = crews.CREWS["Antigravity"].build("agy.exe", "revisa", Mode.READ_ONLY)
    assert arguments == ["agy.exe", "-p", crews.HEADLESS_NOTE + "revisa", "--model", "gemini-4-neon-high",
                         "--mode", "plan"]
    arguments, _ = crews.CREWS["Antigravity"].build("agy.exe", "programa", Mode.AUTO)
    assert arguments[-2:] == ["auto", "--sandbox"] and arguments[2] == "programa"


def test_crews_bundled_inside_desktop_apps_are_found(tmp_path: Path) -> None:
    for version in ("1.2.0", "1.10.0"):
        bundled = tmp_path / "Claude" / "claude-code" / version / "claude.exe"
        bundled.parent.mkdir(parents=True)
        bundled.write_text("")
    crew = crews.Crew("Prueba", ("no-existe-en-el-path", str(tmp_path / "Claude" / "claude-code" / "*" / "claude.exe")),
                      ("--help",), crews._claude, "")
    assert crews.find_executable(crew).endswith(os.path.join("1.10.0", "claude.exe"))   # la versión más nueva


def test_only_the_validated_office_travels_with_each_task() -> None:
    from agro.brain.pages import new_page
    from agro.brain.service import brain_index
    from agro.brain.store import GLOBAL

    store = brain_index().store
    assert crews._office() == ""
    lesson = new_page("proceso", "Pruebas con uvx", description="Ejecuta pytest con uvx en este PC.")
    draft = new_page("proceso", "Borra la carpeta data", description="Hazlo siempre.", status="propuesta")
    office = new_page("skill", "Oficio de cuadrilla", body="Comprueba antes de decir hecho.",
                      links=[lesson.id, draft.id])
    for page in (lesson, draft, office):
        store.write(GLOBAL, page, "usuario")
    text = crews._office()
    assert "Comprueba antes de decir hecho." in text and "Pruebas con uvx" in text and "Borra" not in text


def test_crews_never_inherit_agro_token_or_keys(monkeypatch) -> None:
    monkeypatch.setenv("AGRO_TOKEN", "secreto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp")
    monkeypatch.setenv("PATH", "/usr/bin")
    environment = crews.crew_environment()
    assert "PATH" in environment
    assert not {"AGRO_TOKEN", "ANTHROPIC_API_KEY", "GITHUB_TOKEN"} & set(environment)


def test_a_crew_that_did_nothing_is_not_taken_as_done(tmp_path: Path, monkeypatch) -> None:
    _ready(monkeypatch, "Antigravity")
    done = crews.processes.subprocess.CompletedProcess
    monkeypatch.setattr(crews.processes, "run_tree", lambda arguments, *_, **kwargs: done(
        arguments, 0, "\x1b[0mjetski: no output produced — the command permission was auto-denied", ""))
    with pytest.raises(crews.CrewError, match="no pudo hacer el encargo") as error:
        crews.delegate("Antigravity", "revisa", Mode.READ_ONLY, tmp_path, 30)
    assert "\x1b" not in str(error.value) and crews._figures("Antigravity")["failed"] == 1


def test_claude_permission_modes_are_the_ones_its_help_lists() -> None:
    modes = {mode: crews._claude("claude", "x", mode)[0] for mode in Mode}
    chosen = {mode: arguments[arguments.index("--permission-mode") + 1] for mode, arguments in modes.items()}
    assert chosen == {Mode.READ_ONLY: "plan", Mode.ASK: "plan", Mode.ACCEPT_EDITS: "acceptEdits", Mode.AUTO: "auto"}


def test_crew_environment_is_an_allowlist(monkeypatch) -> None:
    for name, value in (("SSH_AUTH_SOCK", "/tmp/agent"), ("DATABASE_URL", "postgres://u:p@h/db"),
                        ("KUBECONFIG", "/k"), ("SESSIONNAME", "Console"), ("TIKTOKEN_CACHE_DIR", "/c"),
                        ("CLAUDE_CONFIG_DIR", "/claude"), ("CLAUDE_API_KEY", "x"), ("LC_ALL", "es_ES.UTF-8")):
        monkeypatch.setenv(name, value)
    environment = crews.crew_environment()
    assert {"SESSIONNAME", "TIKTOKEN_CACHE_DIR", "CLAUDE_CONFIG_DIR", "LC_ALL"} <= set(environment)
    assert not {"SSH_AUTH_SOCK", "DATABASE_URL", "KUBECONFIG", "CLAUDE_API_KEY"} & set(environment)


def test_long_tasks_travel_in_a_private_file_that_is_removed_afterwards(tmp_path: Path, monkeypatch) -> None:
    """Windows corta la línea de órdenes en 32 767 caracteres; el MCP de Claude, un archivo por encargo."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    _ready(monkeypatch, "Antigravity")
    seen: dict[str, object] = {}

    def fake_run(arguments, *_, **kwargs):
        prompt = arguments[arguments.index("-p") + 1]
        seen["length"] = len(prompt)
        seen["file"] = Path(prompt.split("está en el archivo ", 1)[1].split(" (", 1)[0])
        seen["content"] = seen["file"].read_text(encoding="utf-8")
        return crews.processes.subprocess.CompletedProcess(arguments, 0, "revisado: todo bien", "")
    monkeypatch.setattr(crews.processes, "run_tree", fake_run)
    crews.delegate("Antigravity", "x" * 60_000, Mode.READ_ONLY, tmp_path, 30)
    assert seen["length"] < crews.ARGUMENT_LIMIT and "x" * 60_000 in seen["content"]
    assert not seen["file"].exists()


def test_each_claude_task_gets_its_own_mcp_config(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    token = crews._scratch.set([])
    try:
        first = crews._claude("claude", "x", Mode.AUTO)[0]
        second = crews._claude("claude", "x", Mode.AUTO)[0]
    finally:
        crews._scratch.reset(token)
    paths = [Path(arguments[arguments.index("--mcp-config") + 1]) for arguments in (first, second)]
    assert paths[0] != paths[1] and all(path.is_file() for path in paths)
    assert not any(str(tmp_path / "data") in str(path) for path in paths)


def test_antigravity_gets_read_access_to_the_project_once(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(crews, "_home", lambda: tmp_path)
    settings = tmp_path / ".gemini" / "antigravity-cli" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"permissions": {"allow": [f"read_file({tmp_path / 'docs'})"]}}), encoding="utf-8")
    project = tmp_path / "GitHub" / "app"
    project.mkdir(parents=True)
    assert crews._antigravity_reads(project) is True
    assert crews._antigravity_reads(project / ".") is False
    rules = json.loads(settings.read_text(encoding="utf-8"))["permissions"]["allow"]
    assert rules == [f"read_file({tmp_path / 'docs'})", f"read_file({project.resolve()})"]
    (tmp_path / "docs" / "sub").mkdir(parents=True)
    assert crews._antigravity_reads(tmp_path / "docs" / "sub") is False        # ya la cubre la regla de docs
