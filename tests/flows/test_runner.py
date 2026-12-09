import json
import time
from pathlib import Path

import pytest

from agro.engine import client
from agro.flows import runner, store
from agro.policy.modes import Mode
from agro.workspace.project import current_workspace


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "proyecto"
    root.mkdir()
    (root / "nota.txt").write_text("antiguo\n", encoding="utf-8")
    monkeypatch.setenv("AGRO_WORKSPACE", str(root))
    monkeypatch.setattr(runner, "prepare_principal", lambda: None)   # sin motor real en las pruebas
    return root


def script(monkeypatch, *messages: dict) -> None:
    queue = iter(messages)
    monkeypatch.setattr(client, "chat", lambda history, tools=None, **_: next(queue))


def wait(run_id: str, states=("terminada", "fallida", "detenida", "esperando")) -> dict:
    for _ in range(200):
        run = runner.read(run_id)
        if run["status"] in states:
            return run
        time.sleep(0.05)
    raise AssertionError(f"la ejecución sigue en {runner.read(run_id)['status']}")


def machine(*kinds: str) -> None:
    nodes = [{"id": f"n{index}", "kind": kind, "title": kind.capitalize(), "autonomy": "auto"}
             for index, kind in enumerate(kinds)]
    edges = [[f"n{index}", f"n{index + 1}"] for index in range(len(kinds) - 1)]
    store.save(current_workspace(), "Prueba", nodes, edges)


def test_runs_steps_in_order_and_waits_for_human_review(project: Path, monkeypatch) -> None:
    machine("start", "memory", "agent", "review", "end")
    script(monkeypatch, {"role": "assistant", "content": "Plan hecho: tres tareas."})
    run = runner.start("prueba", "Haz un plan", Mode.ASK)
    waiting = wait(run["id"])
    assert waiting["status"] == "esperando" and waiting["waiting"]["type"] == "revision"
    assert [step["state"] for step in waiting["steps"]] == ["hecho", "hecho", "hecho", "esperando", "pendiente"]
    assert "Plan hecho" in waiting["steps"][2]["output"]
    runner.decide(run["id"], approved=True)
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"


def test_a_function_that_needs_permission_pauses_the_run(project: Path, monkeypatch) -> None:
    machine("start", "agent", "end")
    call = {"id": "c1", "type": "function", "function": {"name": "edit_file", "arguments": json.dumps(
        {"path": "nota.txt", "old_text": "antiguo", "new_text": "nuevo"})}}
    script(monkeypatch, {"role": "assistant", "content": "", "tool_calls": [call]},
           {"role": "assistant", "content": "Cambiado."})
    run = runner.start("prueba", "Cambia la nota", Mode.ASK)
    waiting = wait(run["id"])
    assert waiting["waiting"]["type"] == "permiso" and waiting["waiting"]["pending"]["tool"] == "edit_file"
    runner.decide(run["id"], approved=True)
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and (project / "nota.txt").read_text(encoding="utf-8") == "nuevo\n"


def test_blocks_without_executor_are_refused_before_starting(project: Path) -> None:
    machine("start", "loop", "end")
    with pytest.raises(runner.RunError, match="loop"):
        runner.start("prueba", "x", Mode.ASK)


def test_a_run_cut_by_closing_the_app_is_marked_and_can_be_resumed(project: Path, monkeypatch) -> None:
    machine("start", "agent", "end")
    background = runner._continue_in_background
    monkeypatch.setattr(runner, "_continue_in_background", lambda run_id: None)   # simula el cierre a medias
    run = runner.start("prueba", "Haz algo", Mode.ASK)
    assert runner.recover() == 1
    assert runner.read(run["id"])["status"] == "interrumpida"
    monkeypatch.setattr(runner, "_continue_in_background", background)
    script(monkeypatch, {"role": "assistant", "content": "Listo."})
    runner.resume(run["id"])
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"


def test_only_interrupted_or_failed_runs_resume(project: Path) -> None:
    machine("start", "review", "end")
    run = runner.start("prueba", "x", Mode.ASK)
    wait(run["id"])
    with pytest.raises(runner.RunError):
        runner.resume(run["id"])


def test_a_question_from_agro_pauses_the_run_until_user_answers(project: Path, monkeypatch) -> None:
    machine("start", "agent", "end")
    ask = {"id": "q1", "type": "function", "function": {"name": "preguntar_al_usuario",
                                                         "arguments": json.dumps({"pregunta": "¿Qué rama?"})}}
    script(monkeypatch, {"role": "assistant", "content": "", "tool_calls": [ask]},
           {"role": "assistant", "content": "Hecho en main."})
    run = runner.start("prueba", "Haz algo", Mode.ASK)
    waiting = wait(run["id"])
    assert waiting["waiting"] == {"type": "pregunta", "question": {"text": "¿Qué rama?", "options": []}}
    with pytest.raises(runner.RunError):
        runner.decide(run["id"], approved=True)
    runner.answer(run["id"], "main")
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and done["steps"][1]["output"] == "Hecho en main."


def test_a_run_keeps_working_on_its_project_after_switching_projects(project: Path, tmp_path: Path,
                                                                     monkeypatch) -> None:
    machine("start", "review", "agent", "end")
    edit = {"id": "e1", "type": "function", "function": {"name": "edit_file", "arguments": json.dumps(
        {"path": "nota.txt", "old_text": "antiguo", "new_text": "nuevo"})}}
    script(monkeypatch, {"role": "assistant", "content": "", "tool_calls": [edit]},
           {"role": "assistant", "content": "Cambiado."})
    run = runner.start("prueba", "Cambia la nota", Mode.ACCEPT_EDITS)
    wait(run["id"])
    other = tmp_path / "otro"
    other.mkdir()
    (other / "nota.txt").write_text("antiguo\n", encoding="utf-8")
    monkeypatch.setenv("AGRO_WORKSPACE", str(other))
    runner.decide(run["id"], approved=True)
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"
    assert (project / "nota.txt").read_text(encoding="utf-8") == "nuevo\n"
    assert (other / "nota.txt").read_text(encoding="utf-8") == "antiguo\n"


def test_a_condition_takes_one_branch_and_skips_the_other(project: Path, monkeypatch) -> None:
    nodes = [{"id": "inicio", "kind": "start"}, {"id": "tests", "kind": "condition", "title": "¿Hay pruebas?"},
             {"id": "correr", "kind": "agent", "title": "Correrlas", "autonomy": "auto"},
             {"id": "escribir", "kind": "agent", "title": "Escribirlas", "autonomy": "auto"},
             {"id": "fin", "kind": "end"}]
    edges = [["inicio", "tests"], ["tests", "correr"], ["tests", "escribir"], ["correr", "fin"], ["escribir", "fin"]]
    store.save(current_workspace(), "Rama", nodes, edges, labels={"tests::correr": "Sí", "tests::escribir": "No"})
    script(monkeypatch, {"role": "assistant", "content": "No. No hay carpeta tests."},
           {"role": "assistant", "content": "Pruebas escritas."})
    run = runner.start("rama", "Asegura las pruebas", Mode.ASK)
    done = wait(run["id"], ("terminada", "fallida"))
    states = {step["id"]: step["state"] for step in done["steps"]}
    assert done["status"] == "terminada"
    assert states == {"inicio": "hecho", "tests": "hecho", "correr": "omitido", "escribir": "hecho", "fin": "hecho"}


def test_condition_outputs_must_be_labelled(project: Path) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "c", "kind": "condition"}, {"id": "b", "kind": "end"}]
    with pytest.raises(store.FlowError, match="Sí"):
        store.save(current_workspace(), "Sin etiquetas", nodes, [["a", "c"], ["c", "b"]])


def test_autonomy_review_pauses_after_and_human_before(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "plan", "kind": "agent", "title": "Plan", "autonomy": "review"},
             {"id": "borrar", "kind": "agent", "title": "Borrar", "autonomy": "human"}, {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Autonomia", nodes, [["a", "plan"], ["plan", "borrar"], ["borrar", "z"]])
    script(monkeypatch, {"role": "assistant", "content": "Plan listo."}, {"role": "assistant", "content": "Hecho."})
    run = runner.start("autonomia", "x", Mode.AUTO)
    after = wait(run["id"])
    assert after["waiting"]["when"] == "despues" and after["steps"][1]["output"] == "Plan listo."
    runner.decide(run["id"], approved=True)
    before = wait(run["id"])
    assert before["waiting"]["when"] == "antes" and before["steps"][2]["output"] == ""
    runner.decide(run["id"], approved=True)
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and done["steps"][2]["output"] == "Hecho."


def test_a_failed_step_is_retried(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "b", "kind": "agent", "autonomy": "auto", "retries": 1},
             {"id": "c", "kind": "end"}]
    store.save(current_workspace(), "Reintento", nodes, [["a", "b"], ["b", "c"]])
    calls = iter([client.EngineError("motor caído"), {"role": "assistant", "content": "Bien."}])

    def chat(history, tools=None, **_):
        reply = next(calls)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(client, "chat", chat)
    run = runner.start("reintento", "x", Mode.AUTO)
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and done["steps"][1]["attempts"] == 1


def test_a_crew_step_asks_first_in_ask_mode_and_delegates(project: Path, monkeypatch) -> None:
    from agro.harnesses import crews

    nodes = [{"id": "a", "kind": "start"}, {"id": "b", "kind": "code", "agent": "Codex", "autonomy": "auto",
                                            "timeout": 90}, {"id": "c", "kind": "end"}]
    store.save(current_workspace(), "Cuadrilla", nodes, [["a", "b"], ["b", "c"]])
    seen = {}
    monkeypatch.setattr(crews, "delegate", lambda name, task, mode, root, timeout: seen.update(
        name=name, timeout=timeout, root=root) or "Codex terminó con código 0.")
    run = runner.start("cuadrilla", "Arregla el test", Mode.ASK)
    assert wait(run["id"])["waiting"]["when"] == "antes"
    runner.decide(run["id"], approved=True)
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and seen == {"name": "Codex", "timeout": 90, "root": project}


def test_a_prompt_block_fills_its_template(project: Path, monkeypatch) -> None:
    config = {"systemPrompt": "Eres revisor.", "userTemplate": "Revisa: {{task}}\nAntes: {{previous_output}}",
              "responseFormat": "Markdown", "contextSources": []}
    nodes = [{"id": "a", "kind": "start"}, {"id": "p", "kind": "prompt", "autonomy": "auto", "config": config},
             {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Prompt", nodes, [["a", "p"], ["p", "z"]])
    seen = []

    def chat(history, tools=None, **_):
        seen.append(history[-1]["content"])
        return {"role": "assistant", "content": "Revisado."}
    monkeypatch.setattr(client, "chat", chat)
    run = runner.start("prompt", "el login", Mode.AUTO)
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"
    assert "Eres revisor.\n\nRevisa: el login\nAntes: \n\nFormato de salida: Markdown." in seen[0]


def test_a_fresh_step_does_not_see_the_machine_conversation(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "hacer", "kind": "agent", "autonomy": "auto"},
             {"id": "auditar", "kind": "agent", "autonomy": "auto", "fresh": True}, {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Limpio", nodes, [["a", "hacer"], ["hacer", "auditar"], ["auditar", "z"]])
    lengths = []

    def chat(history, tools=None, **_):
        lengths.append(len(history))
        return {"role": "assistant", "content": "Listo."}
    monkeypatch.setattr(client, "chat", chat)
    run = runner.start("limpio", "x", Mode.AUTO)
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and lengths == [2, 2]
    assert done["steps"][2]["session"] != done["session"]


def test_a_router_follows_the_option_agro_picks(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "r", "kind": "router", "title": "¿Qué tipo de cambio?"},
             {"id": "doc", "kind": "agent", "autonomy": "auto"}, {"id": "bug", "kind": "agent", "autonomy": "auto"},
             {"id": "nuevo", "kind": "agent", "autonomy": "auto"}, {"id": "z", "kind": "end"}]
    edges = [["a", "r"], ["r", "doc"], ["r", "bug"], ["r", "nuevo"], ["doc", "z"], ["bug", "z"], ["nuevo", "z"]]
    store.save(current_workspace(), "Router", nodes, edges,
               labels={"r::doc": "Documentación", "r::bug": "Fallo", "r::nuevo": "Función nueva"})
    script(monkeypatch, {"role": "assistant", "content": "fallo\nEl login se rompe."},
           {"role": "assistant", "content": "Arreglado."})
    run = runner.start("router", "El login falla", Mode.AUTO)
    done = wait(run["id"], ("terminada", "fallida"))
    assert [step["state"] for step in done["steps"] if step["id"] in ("doc", "bug", "nuevo")].count("hecho") == 1
    assert {step["id"]: step["state"] for step in done["steps"]}["bug"] == "hecho"


def test_a_wait_step_resumes_when_due_or_when_user_says_so(project: Path) -> None:
    from datetime import datetime, timedelta

    nodes = [{"id": "a", "kind": "start"}, {"id": "w", "kind": "wait", "timeout": 60}, {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Espera", nodes, [["a", "w"], ["w", "z"]])
    run = runner.start("espera", "x", Mode.AUTO)
    assert wait(run["id"])["waiting"]["type"] == "espera"
    assert runner.wake_up(datetime.now()) == []
    assert runner.wake_up(datetime.now() + timedelta(seconds=61)) == [run["id"]]
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"
    second = runner.start("espera", "y", Mode.AUTO)
    wait(second["id"])
    runner.decide(second["id"], approved=True)
    assert wait(second["id"], ("terminada", "fallida"))["status"] == "terminada"


def test_a_subflow_runs_another_machine_and_continues_when_it_ends(project: Path, monkeypatch) -> None:
    store.save(current_workspace(), "Hija", [{"id": "a", "kind": "start"}, {"id": "h", "kind": "agent",
                                                                            "autonomy": "auto"},
                                             {"id": "z", "kind": "end"}], [["a", "h"], ["h", "z"]])
    store.save(current_workspace(), "Madre", [{"id": "a", "kind": "start"}, {"id": "s", "kind": "subflow",
                                                                             "target": "hija"},
                                              {"id": "z", "kind": "end"}], [["a", "s"], ["s", "z"]])
    script(monkeypatch, {"role": "assistant", "content": "Hecho en la hija."})
    run = runner.start("madre", "x", Mode.AUTO)
    waiting = wait(run["id"])
    child = waiting["waiting"]["child"]
    assert wait(child, ("terminada", "fallida"))["parent"] == run["id"]
    assert runner.wake_up() == [run["id"]]
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and "Hecho en la hija." in done["steps"][1]["output"]


def test_a_step_can_use_an_api_model_without_changing_the_principal(project: Path, monkeypatch) -> None:
    from agro.engine import providers

    providers.save("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", "clave")
    nodes = [{"id": "a", "kind": "start"}, {"id": "b", "kind": "agent", "agent": "API · DeepSeek",
                                            "autonomy": "auto"}, {"id": "c", "kind": "end"}]
    store.save(current_workspace(), "Api", nodes, [["a", "b"], ["b", "c"]])
    used = []

    def chat(history, tools=None, **_):
        used.append(providers.principal())
        return {"role": "assistant", "content": "Hecho por la API."}
    monkeypatch.setattr(client, "chat", chat)
    run = runner.start("api", "x", Mode.AUTO)
    assert wait(run["id"], ("terminada", "fallida"))["status"] == "terminada"
    assert used == ["DeepSeek"] and providers.principal() == providers.LOCAL


@pytest.mark.parametrize("run_id", ["../proveedores", "..\\motor", "abc", "0123456789ab/../x", "", None])
def test_run_ids_cannot_reach_other_files(run_id) -> None:
    with pytest.raises(runner.RunError, match="no válido"):
        runner.read(run_id)


def test_read_only_runs_do_not_write_to_the_brain(project: Path) -> None:
    machine("start", "memory_write", "end")
    run = wait(runner.start("prueba", "Guarda la traza", Mode.READ_ONLY)["id"], ("terminada", "fallida"))
    assert run["status"] == "fallida" and "Solo lectura" in run["steps"][1]["output"]


def test_an_unexpected_error_fails_the_run_instead_of_leaving_it_running(project: Path, monkeypatch) -> None:
    machine("start", "agent", "end")

    def explode(*_args, **_kwargs):
        raise KeyError("campo que no existe")
    monkeypatch.setattr(runner, "_ask_agro", explode)
    run = wait(runner.start("prueba", "Algo", Mode.AUTO)["id"], ("terminada", "fallida"))
    assert run["status"] == "fallida" and "inesperado" in run["steps"][1]["output"]


def test_review_notes_reach_the_step_that_was_approved(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "hacer", "kind": "agent", "title": "Aplicar", "autonomy": "human"},
             {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Notas", nodes, [["a", "hacer"], ["hacer", "z"]])
    seen = []
    monkeypatch.setattr(client, "chat", lambda history, tools=None, **_: seen.append(history[-1]["content"])
                        or {"role": "assistant", "content": "Hecho solo lo aprobado."})
    run = runner.start("notas", "Aplica las mejoras", Mode.AUTO)
    wait(run["id"])
    runner.decide(run["id"], approved=True, notes="Solo la 1 y la 3.")
    done = wait(run["id"], ("terminada", "fallida"))
    assert done["status"] == "terminada" and "Solo la 1 y la 3." in seen[0]


def test_recent_runs_can_be_filtered_by_project(project: Path, monkeypatch) -> None:
    machine("start", "end")
    run = runner.start("prueba", "x", Mode.AUTO)
    wait(run["id"], ("terminada",))
    assert [item["id"] for item in runner.recent("prueba", project=current_workspace().name)] == [run["id"]]
    assert runner.recent("prueba", project="otro proyecto") == []


def test_a_run_with_no_step_left_cannot_be_resumed(project: Path) -> None:
    machine("start", "end")
    run = runner.start("prueba", "x", Mode.AUTO)
    done = wait(run["id"], ("terminada",))
    done.update(status="fallida", next=len(done["steps"]))
    runner._save(done)
    with pytest.raises(runner.RunError, match="ningún paso"):
        runner.resume(run["id"])


def test_a_router_option_must_be_a_whole_word(project: Path, monkeypatch) -> None:
    nodes = [{"id": "a", "kind": "start"}, {"id": "r", "kind": "router", "title": "¿Cuál?"},
             {"id": "x", "kind": "agent", "autonomy": "auto"}, {"id": "y", "kind": "agent", "autonomy": "auto"},
             {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Palabra", nodes, [["a", "r"], ["r", "x"], ["r", "y"], ["x", "z"], ["y", "z"]],
               labels={"r::x": "A", "r::y": "B"})
    script(monkeypatch, {"role": "assistant", "content": "analizando todavía"})
    run = runner.start("palabra", "x", Mode.AUTO)
    failed = wait(run["id"], ("fallida",))
    assert "No se pudo decidir" in failed["steps"][1]["output"]


def test_an_agro_step_that_runs_out_of_time_is_stopped(project: Path, monkeypatch) -> None:
    from agro.agent import assistant

    nodes = [{"id": "a", "kind": "start"}, {"id": "lento", "kind": "agent", "autonomy": "auto", "timeout": 1},
             {"id": "z", "kind": "end"}]
    store.save(current_workspace(), "Lenta", nodes, [["a", "lento"], ["lento", "z"]])
    call = {"id": "c", "type": "function", "function": {"name": "list_dir", "arguments": "{}"}}

    def slow(history, tools=None, **_):
        time.sleep(0.6)
        return {"role": "assistant", "content": "", "tool_calls": [call]}
    monkeypatch.setattr(client, "chat", slow)
    run = runner.start("lenta", "x", Mode.AUTO)
    failed = wait(run["id"], ("fallida",))
    assert "límite de 1 s" in failed["steps"][1]["output"]
    assert not assistant._stop_requests


def test_saving_a_machine_again_keeps_what_user_set_on_the_canvas(project: Path) -> None:
    from agro.tools import machines

    workspace = current_workspace()
    steps = [{"id": "a", "tipo": "start"}, {"id": "b", "tipo": "agent", "necesita": ["a"]},
             {"id": "z", "tipo": "end", "necesita": ["b"]}]
    machines.machine_save(workspace, {"nombre": "Ajustes", "pasos": steps})
    flow = store.read(workspace, "ajustes")
    for node in flow["canvas"]["nodes"]:
        if node["id"] == "b":
            node.update(timeout=120, retries=2, config={"modelo": "x"}, x=777)
    store.save(workspace, "Ajustes", flow["canvas"]["nodes"], flow["canvas"]["edges"])
    steps[1]["instrucciones"] = "Ahora con instrucciones"
    machines.machine_save(workspace, {"nombre": "Ajustes", "pasos": steps})
    node = next(node for node in store.read(workspace, "ajustes")["canvas"]["nodes"] if node["id"] == "b")
    assert (node["timeout"], node["retries"], node["config"], node["x"]) == (120, 2, {"modelo": "x"}, 777)
    assert node["instructions"] == "Ahora con instrucciones"
