"""Proveedores de modelos por API compatibles con OpenAI y qué modelo hace de principal.

La lista (sin claves) está en data/proveedores.json; las claves, en el Administrador de credenciales.
El principal por defecto es el modelo local: AGRO prefiere local y usa API solo cuando el usuario lo elige."""
from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..app import atomic
from ..app.config import load_settings
from . import credentials
from . import settings as engine_settings

LOCAL = "local"
PRESETS = {
    "DeepSeek": "https://api.deepseek.com/v1",
    "OpenAI": "https://api.openai.com/v1",
    "OpenRouter": "https://openrouter.ai/api/v1",
    "Groq": "https://api.groq.com/openai/v1",
    "Google Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}


NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}")


class ProviderError(ValueError):
    """Proveedor mal configurado o inexistente."""


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str


def _file() -> Path:
    return load_settings().data_dir / "proveedores.json"


def _load() -> dict[str, Any]:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"principal": LOCAL, "providers": []}


def _save(data: dict[str, Any]) -> None:
    _file().parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(_file(), data)


def providers() -> list[Provider]:
    return [Provider(**item) for item in _load()["providers"]]


def find(name: str) -> Provider:
    for provider in providers():
        if provider.name == name:
            return provider
    raise ProviderError(f"No hay ningún proveedor llamado {name}.")


def save(name: str, base_url: str, model: str, key: str = "") -> Provider:
    """Guarda un proveedor. Si cambia su dirección, hay que volver a dar la clave: si no, bastaría con cambiar
    la dirección para mandar la clave guardada a otro servidor."""
    name, base_url, model = name.strip(), base_url.strip().rstrip("/"), model.strip()
    if not NAME.fullmatch(name) or name == LOCAL or not model:
        raise ProviderError("Falta el nombre o el modelo (el nombre: letras, cifras, espacios, . _ -).")
    _check_address(base_url)
    previous = next((item for item in providers() if item.name == name), None)
    if not key.strip() and (previous is None or previous.base_url != base_url):
        raise ProviderError("Escribe la clave: es un proveedor nuevo o ha cambiado su dirección.")
    if key.strip():
        credentials.write(credentials.PROVIDER, name, secret=key)
    provider = Provider(name, base_url, model)
    data = _load()
    data["providers"] = [item for item in data["providers"] if item["name"] != name] + [asdict(provider)]
    _save(data)
    return provider


def key(name: str) -> str | None:
    return credentials.read(credentials.PROVIDER, name, legacy=name)


def _check_address(base_url: str) -> None:
    parts = urlsplit(base_url)
    if parts.scheme != "https" or not parts.hostname:
        raise ProviderError("La dirección del proveedor tiene que ser https y llevar servidor.")
    if parts.username or parts.password:
        raise ProviderError("La dirección no puede llevar usuario ni contraseña: la clave va aparte.")
    host = parts.hostname.lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if host == "localhost" or host.endswith((".localhost", ".local")) or (address and not address.is_global):
        raise ProviderError("Un proveedor por API no puede estar en este equipo ni en la red local.")


def remove(name: str) -> None:
    data = _load()
    data["providers"] = [item for item in data["providers"] if item["name"] != name]
    if data["principal"] == name:
        data["principal"] = LOCAL
    _save(data)
    credentials.delete(credentials.PROVIDER, name, legacy=name)


_override: ContextVar[str | None] = ContextVar("provider_override", default=None)


def principal() -> str:
    """El modelo que responde: el elegido para este trabajo (`using`) o el principal del usuario."""
    return _override.get() or _load()["principal"]


@contextmanager
def using(name: str) -> Iterator[None]:
    """Hace que un trabajo concreto (un paso de máquina) use otro modelo sin cambiar el principal del usuario."""
    if name != LOCAL:
        find(name)
        if not key(name):
            raise ProviderError(f"{name} no tiene clave guardada.")
    token = _override.set(name)
    try:
        yield
    finally:
        _override.reset(token)


def set_principal(name: str) -> None:
    if name != LOCAL:
        find(name)
        if not key(name):
            raise ProviderError(f"{name} no tiene clave guardada.")
    data = _load()
    data["principal"] = name
    _save(data)


def target() -> tuple[str, str, dict[str, str]]:
    """Dirección base, modelo y cabeceras del modelo principal."""
    name = principal()
    if name == LOCAL:
        url, model = engine_settings.local_endpoint()
        return url, model, {}
    provider = find(name)
    secret = key(name)
    if not secret:
        raise ProviderError(f"{name} no tiene clave guardada.")
    return provider.base_url, provider.model, {"Authorization": f"Bearer {secret}"}


def label() -> str:
    """Quién responde, para mostrarlo junto a cada respuesta."""
    name = principal()
    return "Modelo local" if name == LOCAL else f"{name} · {find(name).model}"


def overview() -> dict[str, Any]:
    return {"principal": _load()["principal"], "presets": PRESETS,
            "providers": [{**asdict(item), "hasKey": bool(key(item.name))} for item in providers()]}
