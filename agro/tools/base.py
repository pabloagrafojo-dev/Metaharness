"""Forma común de una función del asistente."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..policy.modes import Risk
from ..workspace.project import Workspace


class ToolError(ValueError):
    """La función no pudo completarse. El mensaje vuelve al modelo para que corrija."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, dict[str, Any]]    # propiedades en JSON Schema
    required: tuple[str, ...]
    risk: Risk
    run: Callable[[Workspace, dict[str, Any]], str]
    target: str = ""                         # argumento(s) que identifican sobre qué actúa: «titulo|programa»

    def target_of(self, arguments: dict[str, Any]) -> str:
        """Lo que se enseña en el permiso y queda en la auditoría: el primer argumento de `target` con valor."""
        for name in filter(None, self.target.split("|")):
            value = arguments.get(name)
            if value not in (None, ""):
                return str(value)
        return ""

    def schema(self) -> dict[str, Any]:
        parameters = {"type": "object", "properties": self.parameters, "required": list(self.required)}
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": parameters}}
