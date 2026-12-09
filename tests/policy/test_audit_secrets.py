"""Secretos que no pueden llegar al registro de auditoría (A-05)."""
import pytest

from agro.policy.audit import mask_secrets


@pytest.mark.parametrize(("text", "secret"), [
    ('{"api_key": "sk-1234567890abcdefghij"}', "sk-1234567890"),
    ("Authorization: Bearer abcdefghijklmnop123", "abcdefghijklmnop123"),
    ("curl --token supersecreto123 https://x", "supersecreto123"),
    ("git clone https://usuario:contrasena123@github.com/x.git", "contrasena123"),
    ("export OPENAI_API_KEY=sk-proj-AAAAAAAAAAAAAAAAAAAAAAAA", "AAAAAAAAAAAA"),
    ("clave suelta ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123", "ghp_ABCDEF"),
    ("AKIAABCDEFGHIJKLMNOP y nada más", "AKIAABCDEFGHIJKLMNOP"),
    ("-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----", "MIIEow"),
    ("password: hunter2!!", "hunter2"),
    ("Contraseña = 'gatito2026'", "gatito2026"),
])
def test_secrets_are_hidden(text: str, secret: str) -> None:
    masked = mask_secrets(text)
    assert secret not in masked and "***" in masked or "oculta" in masked


def test_ordinary_text_stays_readable() -> None:
    text = "Leí el token de la conversación y edité notas/saludo.txt con la palabra clave del taller."
    assert mask_secrets(text) == text
