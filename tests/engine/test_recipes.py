from agro.engine import client, providers, recipes


def test_qwen4_gets_its_recipe_and_other_models_a_fallback() -> None:
    sampling, source = recipes.sampling_for("Qwen4-35B-A3B-UD-Q4_K_M")
    assert sampling == {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "presence_penalty": 0.0}
    assert source.startswith("https://")
    assert recipes.sampling_for("otro-modelo") == ({"temperature": 0.7}, "")


def test_sampling_goes_only_to_the_local_engine(monkeypatch) -> None:
    sent = []
    monkeypatch.setattr(client, "call", lambda url, payload, headers=None, who="": sent.append(payload) or
                        {"choices": [{"message": {"role": "assistant", "content": "ok"}}]})
    monkeypatch.setattr(providers, "target", lambda: ("http://127.0.0.1:8080/v1", "qwen4-35b-a3b", {}))
    client.chat([{"role": "user", "content": "hola"}])
    assert sent[-1]["top_k"] == 20 and sent[-1]["temperature"] == 1.0
    monkeypatch.setattr(providers, "target", lambda: ("https://api.x/v1", "otro", {"Authorization": "Bearer k"}))
    monkeypatch.setattr(providers, "principal", lambda: "DeepSeek")
    client.chat([{"role": "user", "content": "hola"}])
    assert "top_k" not in sent[-1] and "temperature" not in sent[-1]
