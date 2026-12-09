import base64
import json

import pytest

from agro.agent import assistant, context, images
from agro.engine import client
from agro.policy.modes import Mode

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000")


def call(name: str, arguments: dict, call_id: str) -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def test_agro_sees_an_image_after_all_tool_results(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    (tmp_path / "captura.png").write_bytes(PNG)
    (tmp_path / "nota.txt").write_text("hola\n", encoding="utf-8")
    histories = []
    replies = iter([{"role": "assistant", "content": "", "tool_calls": [
        call("ver_imagen", {"path": "captura.png"}, "a"), call("read_file", {"path": "nota.txt"}, "b")]},
        {"role": "assistant", "content": "Es un píxel."}])

    def chat(history, tools=None, **_):
        histories.append(history)
        return next(replies)
    monkeypatch.setattr(client, "chat", chat)
    assistant.send("¿Qué hay en la captura?", Mode.ASK)
    roles = [message["role"] for message in histories[1][-4:]]
    assert roles == ["assistant", "tool", "tool", "user"]
    image = histories[1][-1]["content"][1]["image_url"]["url"]
    assert image.startswith("data:image/png;base64,")


def test_only_recent_images_travel_and_count() -> None:
    url = "data:image/png;base64," + "A" * 90000
    picture = {"role": "user", "content": [{"type": "text", "text": "[Imagen x]"},
                                            {"type": "image_url", "image_url": {"url": url}}]}
    messages = [picture, picture, picture]
    recent = images.only_recent(messages)
    assert isinstance(recent[0]["content"], str) and images.image_count(recent[2]["content"]) == 1
    assert context.estimate_tokens(messages) < 3000     # la imagen no se cuenta por su base64


def test_pasted_images_are_checked() -> None:
    good = "data:image/png;base64," + base64.b64encode(PNG).decode()
    assert images.pasted("mira", [good])[1]["image_url"]["url"] == good
    with pytest.raises(ValueError):
        images.pasted("mira", ["data:text/html;base64,PHNjcmlwdD4="])
