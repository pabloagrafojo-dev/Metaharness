"""Catálogo de funciones disponibles para el asistente."""
from __future__ import annotations

from typing import Any

from . import (
    computer,
    conversation,
    crews,
    documents,
    files,
    git,
    machines,
    memory,
    projects,
    shell,
    subagents,
    vision,
    web,
    workorders,
)
from .base import Tool, ToolError

MODULES = (files, documents, vision, computer, shell, git, memory, web, crews, workorders, machines, conversation,
           subagents, projects)
TOOLS: dict[str, Tool] = {tool.name: tool for module in MODULES for tool in module.TOOLS}


def all_tools() -> list[Tool]:
    """Las funciones propias de AGRO y las de los conectores que el usuario ha añadido."""
    from ..connectors import registry as connectors  # los conectores usan la forma de Tool de este paquete

    return [*TOOLS.values(), *connectors.tools()]


# Nombres antiguos que aún pueden aparecer en conversaciones guardadas o páginas del cerebro de antes
LEGACY_NAMES = {"preguntar_a_" + "pablo": "preguntar_al_usuario"}


def find(name: str) -> Tool | None:
    name = LEGACY_NAMES.get(name, name)
    if name in TOOLS:
        return TOOLS[name]
    return next((tool for tool in all_tools() if tool.name == name), None)


def get(name: str) -> Tool:
    tool = find(name)
    if tool is None:
        raise ToolError(f"No existe la función {name}.")
    return tool


def schemas() -> list[dict[str, Any]]:
    return [tool.schema() for tool in all_tools()]
