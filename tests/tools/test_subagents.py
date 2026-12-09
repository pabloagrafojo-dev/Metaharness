import json

from agro.agent import assistant
from agro.engine import client
from agro.policy.modes import Mode


def call(name: str, arguments: dict, call_id: str) -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def test_a_subagent_investigates_with_a_clean_read_only_context(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    (tmp_path / "config.toml").write_text("puerto = 8765\n", encoding="utf-8")
    histories: list = []
    replies = iter([
        {"role": "assistant", "content": "", "tool_calls": [call("investigar", {"encargo": "¿Qué puerto usa?"}, "a")]},
        {"role": "assistant", "content": "", "tool_calls": [call("read_file", {"path": "config.toml"}, "b")]},
        {"role": "assistant", "content": "El puerto es 8765 (config.toml)."},
        {"role": "assistant", "content": "Usa el 8765."},
    ])

    def chat(history, tools=None, **_):
        histories.append(history)
        return next(replies)
    monkeypatch.setattr(client, "chat", chat)
    turn = assistant.send("Mira qué puerto usa el proyecto", Mode.ASK)
    assert turn["reply"] == "Usa el 8765."
    subagent_first = histories[1]
    assert len(subagent_first) == 2 and "Encargo: ¿Qué puerto usa?" in subagent_first[1]["content"]
    assert "Solo lectura" in subagent_first[0]["content"]
    assert "Informe del subagente (1 consultas)" in histories[3][-1]["content"]


def test_stopping_the_conversation_stops_its_subagent_and_leaves_no_session(tmp_path, monkeypatch) -> None:
    from agro.agent import sessions
    from agro.app.storage import open_database

    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    parent_id = "a" * 32
    replies = iter([
        {"role": "assistant", "content": "", "tool_calls": [call("investigar", {"encargo": "Lee mucho"}, "a")]},
        {"role": "assistant", "content": "", "tool_calls": [call("list_dir", {"path": "."}, "b")]},
        {"role": "assistant", "content": "", "tool_calls": [call("list_dir", {"path": "."}, "c")]},
        {"role": "assistant", "content": "Vale, paro."},
    ])

    def chat(history, tools=None, **_):
        reply = next(replies)
        if reply["tool_calls"][0]["id"] == "b" if reply.get("tool_calls") else False:
            assistant.stop(parent_id)        # el usuario pulsa Detener mientras trabaja el subagente
        return reply
    monkeypatch.setattr(client, "chat", chat)
    turn = assistant.send("Investiga", Mode.ASK, parent_id)
    assert turn["reply"] == assistant.STOPPED
    with open_database() as db:
        ids = {row["id"] for row in db.execute("SELECT id FROM sessions")}
    assert ids == {parent_id} and not assistant._children
    assert sessions.load(parent_id) is not None


def test_engine_failure_in_a_subagent_is_a_tool_error(tmp_path, monkeypatch) -> None:
    import pytest

    from agro.engine.client import EngineError
    from agro.tools import subagents
    from agro.tools.base import ToolError
    from agro.workspace.project import Workspace

    def boom(*args, **kwargs):
        raise EngineError("el motor no responde")
    monkeypatch.setattr(assistant, "send", boom)
    with pytest.raises(ToolError, match="no pudo terminar"):
        subagents.investigate(Workspace("P", tmp_path), {"encargo": "x"})


def test_old_screenshots_are_not_kept_forever_in_the_database() -> None:
    from agro.agent import images, sessions

    picture = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + "A" * 5000}}
    messages = [{"role": "user", "content": [{"type": "text", "text": f"captura {n}"}, picture]} for n in range(6)]
    session = sessions.Session(id="b" * 32, mode=Mode.ASK, messages=messages)
    sessions.save(session)
    stored = sessions.load("b" * 32)
    assert sum(images.image_count(message["content"]) for message in stored.messages) == images.KEEP_LAST
    assert "captura 0" in images.text_of(stored.messages[0]["content"])
