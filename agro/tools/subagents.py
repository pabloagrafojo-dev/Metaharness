"""Subagentes: AGRO encarga una investigación a otro AGRO con el contexto limpio y solo lectura.

Sirve para mirar mucho código o muchas páginas sin llenar la conversación principal: el subagente lee lo que
haga falta y devuelve un informe corto. No puede escribir ni abrir otros subagentes."""
from __future__ import annotations

from contextvars import ContextVar
from typing import Any
from uuid import uuid4

from ..policy.modes import Mode, Risk
from ..workspace.project import Workspace, pinned
from .base import Tool, ToolError

REPORT_RULES = ("Eres un subagente de investigación de AGRO, con contexto limpio y solo lectura. Investiga lo "
                "que se te encarga con las funciones de lectura, sin preguntar al usuario. Termina con un informe "
                "breve: qué encontraste, dónde (rutas o ids del cerebro) y qué no pudiste comprobar.")
_inside: ContextVar[bool] = ContextVar("inside_subagent", default=False)


def investigate(workspace: Workspace, args: dict[str, Any]) -> str:
    # El asistente usa este catálogo de funciones: se importa al usarlo para no hacer un ciclo.
    from ..agent import assistant, sessions
    from ..engine.client import EngineError

    if _inside.get():
        raise ToolError("Un subagente no puede abrir otros subagentes.")
    parent = sessions.ACTIVE_SESSION.get()
    child = uuid4().hex
    token = _inside.set(True)
    try:
        # Mismo proyecto aunque el usuario cambie de pestaña; para si se para la conversación que lo abrió
        with pinned(workspace), assistant.child_of(parent.id if parent else None, child):
            turn = assistant.send(f"{REPORT_RULES}\n\nEncargo: {args['encargo']}", Mode.READ_ONLY, child)
    except EngineError as error:
        raise ToolError(f"El subagente no pudo terminar: {error}") from error
    finally:
        _inside.reset(token)
        sessions.delete(child)        # su conversación no se guarda: lo que importa vuelve en el informe
    if turn["question"]:
        return f"El subagente no pudo seguir sin un dato: {turn['question']['text']}"
    steps = len(turn["steps"])
    return f"Informe del subagente ({steps} consultas):\n{turn['reply'] or 'Sin respuesta.'}"


TOOLS = (
    Tool("investigar", "Encarga una investigación a un subagente con contexto limpio y solo lectura (archivos, "
         "git, cerebro y búsqueda web; sin abrir páginas). "
         "Devuelve un informe corto. Úsalo para explorar mucho sin llenar esta conversación; "
         "da un encargo concreto y autosuficiente, porque el subagente no ve esta charla.",
         {"encargo": {"type": "string"}}, ("encargo",), Risk.READ, investigate, "encargo"),
)
