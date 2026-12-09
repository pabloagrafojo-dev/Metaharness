"""Rutas de los conectores MCP que el usuario añade."""
from __future__ import annotations

from typing import Any

from ..connectors import registry as connectors


def overview(query: dict[str, str]) -> dict[str, Any]:
    return {"connectors": connectors.overview()}


def save(payload: dict[str, Any]) -> dict[str, Any]:
    connectors.save(payload)
    return connect({})


def remove(payload: dict[str, Any]) -> dict[str, Any]:
    connectors.remove(str(payload.get("name", "")))
    return overview({})


def connect(payload: dict[str, Any]) -> dict[str, Any]:
    """Arranca los conectores activos (o vuelve a intentarlo con uno que falló) y devuelve su estado."""
    if payload.get("name"):
        connectors.disconnect(str(payload["name"]))
    connectors.tools()
    return overview({})


GET_ROUTES = {"api/connectors": overview}
POST_ROUTES = {"/api/connectors/save": save, "/api/connectors/remove": remove, "/api/connectors/connect": connect}
