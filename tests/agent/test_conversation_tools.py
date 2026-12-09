import json

from agro.agent import assistant, sessions
from agro.engine import client
from agro.policy.modes import Mode


def script(monkeypatch, *messages: dict) -> list:
    seen: list = []
    queue = iter(messages)

    def chat(history, tools=None, **_):
        seen.append(history)
        return next(queue)
    monkeypatch.setattr(client, "chat", chat)
    return seen


def call(name: str, arguments: dict, call_id: str = "c1") -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def test_agro_asks_one_question_and_waits_for_the_answer(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    question = {"pregunta": "¿Rama nueva o la actual?", "opciones": ["Nueva", "Actual"]}
    seen = script(monkeypatch,
                  {"role": "assistant", "content": "", "tool_calls": [call("preguntar_al_usuario", question)]},
                  {"role": "assistant", "content": "Vale, en una rama nueva."})
    turn = assistant.send("Arregla el login", Mode.ASK)
    assert turn["question"] == {"text": "¿Rama nueva o la actual?", "options": ["Nueva", "Actual"]}
    assert turn["reply"] is None and turn["pending"] is None and len(seen) == 1
    answered = assistant.send("Nueva", Mode.ASK, turn["session"])
    assert answered["reply"] == "Vale, en una rama nueva."
    assert "El usuario responde: Nueva" in seen[1][-1]["content"]


def test_task_list_is_kept_in_the_conversation(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    tasks = [{"texto": "Leer el código", "estado": "hecha"}, {"texto": "Corregir", "estado": "en_marcha"}]
    script(monkeypatch,
           {"role": "assistant", "content": "", "tool_calls": [call("lista_de_tareas", {"tareas": tasks})]},
           {"role": "assistant", "content": "Sigo."})
    turn = assistant.send("Corrige el fallo", Mode.READ_ONLY)
    assert turn["tasks"] == [{"text": "Leer el código", "state": "hecha"}, {"text": "Corregir", "state": "en_marcha"}]
    assert sessions.load(turn["session"]).tasks == turn["tasks"]
