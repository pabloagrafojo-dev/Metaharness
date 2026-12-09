from pathlib import Path

from agro.flows import store
from agro.tools import machines
from agro.workspace.project import Workspace


def test_assistant_can_save_read_and_list_a_machine(tmp_path: Path) -> None:
    workspace = Workspace("P", tmp_path)
    steps = [{"id": "inicio", "tipo": "start"}, {"id": "plan", "tipo": "agent", "titulo": "Planificar",
             "instrucciones": "Divide en tareas", "necesita": ["inicio"]},
             {"id": "revisar", "tipo": "review", "necesita": ["plan"]},
             {"id": "fin", "tipo": "end", "necesita": ["revisar"]}]
    assert "versión 1" in machines.machine_save(workspace, {"nombre": "Cambio rápido", "pasos": steps})
    text = machines.machine_read(workspace, {"id": "cambio-rapido"})
    assert "2. [agent] Planificar · necesita: inicio" in text and "Divide en tareas" in text
    assert "cambio-rapido · Cambio rápido (v1, 4 pasos)" in machines.machines_list(workspace, {})
    canvas = store.read(workspace, "cambio-rapido")["canvas"]["nodes"]
    assert [node["x"] for node in canvas] == [120, 420, 720, 1020]


def test_assistant_starts_a_machine_and_reads_its_state(tmp_path: Path, monkeypatch) -> None:
    from agro.flows import runner
    started = {"id": "abc", "name": "Cambio rápido", "status": "en_marcha", "waiting": None,
               "steps": [{"title": "Planificar", "kind": "agent", "state": "hecho", "output": "3 tareas"}]}
    monkeypatch.setattr(runner, "start", lambda flow, request, mode: started)
    monkeypatch.setattr(runner, "read", lambda run_id: started)
    workspace = Workspace("P", tmp_path)
    assert "Ejecución abc" in machines.machine_run(workspace, {"id": "cambio-rapido", "peticion": "arregla"})
    assert "- Planificar: hecho · 3 tareas" in machines.machine_status(workspace, {"ejecucion": "abc"})


def test_a_brain_skill_is_exported_as_skill_md(tmp_path: Path) -> None:
    from agro.brain.pages import new_page
    from agro.brain.service import brain_index
    from agro.brain.store import GLOBAL
    from agro.tools import memory

    page = new_page("skill", "Revisar diffs", description="Revisa un diff: úsala al cerrar una tarea.",
                    body="1. Lee el diff.\n2. Busca riesgos.")
    brain_index().store.write(GLOBAL, page, "semilla")
    result = memory.skill_export(Workspace("P", tmp_path), {"id": "global/skill-revisar-diffs"})
    assert ".claude/skills/revisar-diffs/SKILL.md" in result and ".agents/skills/revisar-diffs/SKILL.md" in result
    text = (tmp_path / ".agents/skills/revisar-diffs/SKILL.md").read_text(encoding="utf-8")
    assert text.startswith('---\nname: revisar-diffs\ndescription: "Revisa un diff: úsala al cerrar una tarea."\n---\n')
    assert "1. Lee el diff." in text
