"""Funciones de la propia conversación: preguntar al usuario y llevar la lista de tareas a la vista."""
from __future__ import annotations

from typing import Any

from ..agent.sessions import ACTIVE_SESSION
from ..policy.modes import Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError

ASK = "preguntar_al_usuario"
STATES = ("pendiente", "en_marcha", "hecha", "bloqueada")
MAX_TASKS = 30


def ask(workspace: Workspace, args: dict[str, Any]) -> str:
    # El asistente detiene el turno al ver esta función y espera la respuesta: solo llega aquí sin pregunta.
    if not str(args.get("pregunta", "")).strip():
        raise ToolError("Falta la pregunta: escríbela en «pregunta».")
    raise ToolError("preguntar_al_usuario solo funciona dentro de una conversación.")


def tasks(workspace: Workspace, args: dict[str, Any]) -> str:
    session = ACTIVE_SESSION.get()
    if session is None:
        raise ToolError("La lista de tareas solo existe dentro de una conversación.")
    items = args["tareas"]
    if not isinstance(items, list) or len(items) > MAX_TASKS:
        raise ToolError(f"La lista lleva entre 0 y {MAX_TASKS} tareas.")
    clean = []
    for item in items:
        text, state = str(item.get("texto", "")).strip(), str(item.get("estado", "pendiente"))
        if not text or state not in STATES:
            raise ToolError(f"Cada tarea lleva texto y un estado de: {', '.join(STATES)}.")
        clean.append({"text": text, "state": state})
    session.tasks = clean
    done = sum(1 for item in clean if item["state"] == "hecha")
    return f"Lista actualizada: {done} de {len(clean)} hechas."


TOOLS = (
    Tool(ASK, "Hazle UNA pregunta al usuario y espera su respuesta antes de seguir. Úsala cuando te falte un dato "
         "que no puedes averiguar tú y adivinar saldría caro. Si hay respuestas típicas, ofrécelas en opciones "
         "(El usuario puede escribir otra).",
         {"pregunta": {"type": "string"}, "opciones": {"type": "array", "items": {"type": "string"}}},
         ("pregunta",), Risk.READ, ask, "pregunta"),
    Tool("lista_de_tareas", "Muestra al usuario la lista de tareas de este encargo y su estado. Mándala entera "
         "cada vez. Úsala en trabajos de más de tres pasos y marca cada tarea en cuanto cambie; «hecha» solo "
         "con la prueba delante.",
         {"tareas": {"type": "array", "items": {"type": "object", "properties": {
             "texto": {"type": "string"}, "estado": {"type": "string", "enum": list(STATES)}},
             "required": ["texto"]}}},
         ("tareas",), Risk.READ, tasks),
)
