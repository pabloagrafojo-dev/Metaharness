"""Rutas de proveedores por API: listar (sin claves), guardar, quitar, elegir principal y probar."""
from __future__ import annotations

from typing import Any

from ..engine import client, credentials, providers


def listing(query: dict[str, str]) -> dict[str, Any]:
    return providers.overview()


def save(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        providers.save(str(payload.get("name", "")), str(payload.get("base_url", "")), str(payload.get("model", "")),
                       str(payload.get("key", "")))
    except credentials.CredentialError as error:
        raise ValueError(str(error)) from error
    return providers.overview()


def remove(payload: dict[str, Any]) -> dict[str, Any]:
    providers.remove(str(payload.get("name", "")))
    return providers.overview()


def choose(payload: dict[str, Any]) -> dict[str, Any]:
    providers.set_principal(str(payload.get("name", providers.LOCAL)))
    return providers.overview()


def test(payload: dict[str, Any]) -> dict[str, Any]:
    """Una petición mínima al proveedor, sin cambiar el principal."""
    provider = providers.find(str(payload.get("name", "")))
    key = providers.key(provider.name)
    if not key:
        raise ValueError(f"{provider.name} no tiene clave guardada.")
    answer = client.call(f"{provider.base_url}/chat/completions",
                          {"model": provider.model, "max_tokens": 8,
                           "messages": [{"role": "user", "content": "Responde solo: ok"}]},
                          {"Authorization": f"Bearer {key}"}, f"el proveedor {provider.name}")
    text = ((answer.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return {"ok": True, "reply": text.strip()[:80]}


GET_ROUTES = {"api/providers": listing}
POST_ROUTES = {"/api/providers/save": save, "/api/providers/remove": remove, "/api/providers/principal": choose,
               "/api/providers/test": test}
