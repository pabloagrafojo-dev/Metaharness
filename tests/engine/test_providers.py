import json

import pytest

from agro.app.config import load_settings
from agro.engine import client, credentials, providers


def test_keys_never_reach_the_file_and_local_is_the_default() -> None:
    assert providers.principal() == providers.LOCAL
    providers.save("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", key="sk-secreta-123")
    saved = (load_settings().data_dir / "proveedores.json").read_text(encoding="utf-8")
    assert "sk-secreta" not in saved and providers.key("DeepSeek") == "sk-secreta-123"
    assert providers.overview()["providers"] == [{"name": "DeepSeek", "base_url": "https://api.deepseek.com/v1",
                                                  "model": "deepseek-chat", "hasKey": True}]


def test_chat_goes_to_the_chosen_provider_with_its_key(monkeypatch) -> None:
    providers.save("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", key="sk-1")
    providers.set_principal("DeepSeek")
    sent = {}

    def fake_call(url, payload, headers=None, who=""):
        sent.update(url=url, model=payload["model"], auth=(headers or {}).get("Authorization"))
        return {"choices": [{"message": {"role": "assistant", "content": "hola"}}]}

    monkeypatch.setattr(client, "call", fake_call)
    assert client.chat([{"role": "user", "content": "hola"}])["content"] == "hola"
    assert sent == {"url": "https://api.deepseek.com/v1/chat/completions", "model": "deepseek-chat",
                    "auth": "Bearer sk-1"}


def test_refuses_plain_http_providers_without_keys_and_removal_returns_to_local() -> None:
    with pytest.raises(providers.ProviderError):
        providers.save("Raro", "http://ejemplo.com/v1", "m")
    with pytest.raises(providers.ProviderError, match="clave"):
        providers.save("SinClave", "https://ejemplo.com/v1", "m")
    providers.save("Otro", "https://ejemplo.com/v1", "m", key="k")
    providers.set_principal("Otro")
    providers.remove("Otro")
    assert providers.principal() == providers.LOCAL and providers.key("Otro") is None
    assert json.loads((load_settings().data_dir / "proveedores.json").read_text())["principal"] == "local"


def test_changing_the_address_needs_the_key_again() -> None:
    providers.save("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", key="sk-real")
    providers.save("DeepSeek", "https://api.deepseek.com/v1", "deepseek-reasoner")        # misma dirección: vale
    with pytest.raises(providers.ProviderError, match="clave"):
        providers.save("DeepSeek", "https://atacante.example/v1", "deepseek-chat")
    assert providers.find("DeepSeek").base_url == "https://api.deepseek.com/v1"


@pytest.mark.parametrize("url", ["https://", "https://127.0.0.1/v1", "https://localhost/v1", "https://192.168.1.5/v1",
                                 "https://[::1]/v1", "https://user:pass@api.example.com/v1", "https://10.0.0.1"])
def test_addresses_on_this_machine_or_the_lan_are_refused(url: str) -> None:
    with pytest.raises(providers.ProviderError):
        providers.save("Raro", url, "m", key="k")


def test_a_provider_cannot_read_a_connector_secret() -> None:
    credentials.write(credentials.CONNECTOR, "github", "GITHUB_TOKEN", secret="ghp_secreto")
    with pytest.raises(providers.ProviderError):
        providers.save("conector-github-GITHUB_TOKEN", "https://api.example.com/v1", "m")
    assert providers.key("conector-github-GITHUB_TOKEN") is None


def test_keys_saved_with_the_old_names_are_moved() -> None:
    credentials._backend.write("AGRO/DeepSeek", "sk-vieja")
    assert providers.key("DeepSeek") == "sk-vieja"
    assert credentials._backend.read("AGRO/DeepSeek") is None
    assert credentials._backend.read("AGRO/proveedor/DeepSeek") == "sk-vieja"


def test_the_local_engine_is_reached_where_motor_json_says(monkeypatch) -> None:
    from agro.engine import settings

    monkeypatch.delenv("AGRO_ENGINE_URL", raising=False)
    monkeypatch.delenv("AGRO_ENGINE_MODEL", raising=False)
    settings.save(settings.EngineSettings(server="s", model="m", vision="", port=8099, alias="otro-alias"))
    assert providers.target()[:2] == ("http://127.0.0.1:8099/v1", "otro-alias")
