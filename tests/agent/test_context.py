from agro.agent import context
from agro.agent.sessions import Session
from agro.brain.service import brain_index, project_of
from agro.engine import client
from agro.engine import settings as engine_settings
from agro.policy.modes import Mode


def long_session() -> Session:
    messages = []
    for turn in range(12):
        messages.append({"role": "user", "content": f"Petición {turn}: " + "x" * 400})
        messages.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"c{turn}", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}]})
        messages.append({"role": "tool", "tool_call_id": f"c{turn}", "content": "dato " * 100})
        messages.append({"role": "assistant", "content": f"Respuesta {turn}"})
    return Session(id="abcdef123456", mode=Mode.ASK, messages=messages)


def test_compacts_when_full_and_saves_a_session_page(monkeypatch) -> None:
    engine_settings.save(engine_settings.EngineSettings(server="s", model="m", vision="", context=4096))
    monkeypatch.setattr(client, "complete", lambda messages, **_: "Objetivo: probar.\nPendiente: nada.")
    session = long_session()
    assert context.compact_if_needed(session, "Proyecto")
    assert session.messages[0]["content"].startswith(context.SUMMARY_MARK)
    assert session.messages[1]["role"] == "assistant"        # nunca dos mensajes del usuario seguidos
    assert session.messages[2]["role"] == "user"             # no separa llamadas de sus resultados
    assert len(session.messages) <= context.KEEP_RECENT + 2
    pages = brain_index().store.pages(project_of("Proyecto"))
    assert [page.type for _, page in pages] == ["sesion"] and "probar" in pages[0][1].body


def test_does_nothing_while_there_is_room(monkeypatch) -> None:
    engine_settings.save(engine_settings.EngineSettings(server="s", model="m", vision="", context=147456))
    session = long_session()
    before = list(session.messages)
    assert not context.compact_if_needed(session, "Proyecto")
    assert session.messages == before
    assert context.usage(session)["limit"] == 147456


def test_a_long_single_turn_also_compacts_without_splitting_calls(monkeypatch) -> None:
    engine_settings.save(engine_settings.EngineSettings(server="s", model="m", vision="", context=4096))
    sent = []
    monkeypatch.setattr(client, "complete", lambda messages, **_: sent.append(messages) or "Resumen.")
    messages = [{"role": "user", "content": "Haz una obra grande."}]
    for step in range(30):
        messages.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"c{step}", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}]})
        messages.append({"role": "tool", "tool_call_id": f"c{step}", "content": "dato " * 300})
    session = Session(id="abcdef123457", mode=Mode.READ_ONLY, messages=messages)
    assert context.compact_if_needed(session, "Proyecto", save=False)
    roles = [message["role"] for message in session.messages]
    assert roles[0] == "user" and roles[1] == "assistant" and "tool" not in roles[:2]
    assert brain_index().store.pages(project_of("Proyecto")) == []          # Solo lectura: no escribe
    assert len(sent[0][1]["content"]) <= int(4096 * context.TRANSCRIPT_SHARE * context.CHARS_PER_TOKEN) + 60


def test_overhead_counts_instructions_and_tool_schemas() -> None:
    session = Session(id="abcdef123458", mode=Mode.ASK, messages=[{"role": "user", "content": "hola"}])
    extra = context.overhead_tokens("x" * 3200, [{"type": "function"}] * 10)
    assert extra >= 1000 and context.usage(session, extra)["used"] >= context.usage(session)["used"] + 1000


def test_a_model_that_returns_no_summary_does_not_stop_the_turn(monkeypatch) -> None:
    """Qwen puede gastar el tope pensando: se reintenta con más margen y, si no, queda un extracto literal."""
    engine_settings.save(engine_settings.EngineSettings(server="s", model="m", vision="", context=4096))
    budgets = []

    def empty(messages, max_tokens=700):
        budgets.append(max_tokens)
        raise client.EngineError("El motor no devolvió texto.")
    monkeypatch.setattr(client, "complete", empty)
    session = long_session()
    assert context.compact_if_needed(session, "Proyecto", save=False)
    assert budgets == [context.SUMMARY_TOKENS, context.SUMMARY_TOKENS * 4]
    assert "extracto literal" in session.messages[0]["content"] and "Petición 0" in session.messages[0]["content"]
