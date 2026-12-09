"""Rutas de proyectos: cuáles hay abiertos, cuál está activo, abrir, cambiar y quitar."""
from __future__ import annotations

from typing import Any

from ..brain.service import project_of
from ..workspace import registry


def workspaces(query: dict[str, str] | None = None) -> dict[str, Any]:
    current = registry.active()
    return {"active": current.name,
            "projects": [{"name": project.name, "root": project.root, "branch": registry.branch(project.root),
                          "brain": project_of(project.name)} for project in registry.projects()]}


def add(payload: dict[str, Any]) -> dict[str, Any]:
    root = payload.get("root")
    if not isinstance(root, str) or not root.strip():
        raise ValueError("Falta la carpeta del proyecto.")
    registry.add(root, str(payload.get("name", "")))
    return workspaces()


def activate(payload: dict[str, Any]) -> dict[str, Any]:
    registry.activate(str(payload.get("name", "")))
    return workspaces()


def remove(payload: dict[str, Any]) -> dict[str, Any]:
    registry.remove(str(payload.get("name", "")))
    return workspaces()


GET_ROUTES = {"api/workspaces": workspaces}
POST_ROUTES = {"/api/workspaces/add": add, "/api/workspaces/activate": activate, "/api/workspaces/remove": remove}
