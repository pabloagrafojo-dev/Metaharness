"""Funciones de máquinas para AGRO: conocerlas, seguirlas y mejorarlas añadiendo piezas."""
from __future__ import annotations

from typing import Any

from ..flows import store, templates
from ..policy.modes import ACTIVE_MODE, Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError


def machines_list(workspace: Workspace, args: dict[str, Any]) -> str:
    found = store.list_flows(workspace)
    return "\n".join(f"- {item['id']} · {item['name']} (v{item['version']}, {item['steps']} pasos)" for item in found) \
        or "Este proyecto no tiene máquinas guardadas."


def machine_read(workspace: Workspace, args: dict[str, Any]) -> str:
    try:
        flow = store.read(workspace, str(args["id"]))
    except store.FlowError as error:
        raise ToolError(str(error)) from error
    lines = [f"# {flow['name']} (v{flow['version']})", flow.get("goal", "")]
    lines += [f"{index}. [{step['kind']}] {step['title']} · necesita: {_needs(step)}"
              + (f"\n   {step['instructions']}" if step.get("instructions") else "")
              for index, step in enumerate(flow["steps"], 1)]
    return "\n".join(lines)


def _needs(step: dict[str, Any]) -> str:
    branches = step.get("when", {})
    return ", ".join(f"{need} (rama {branches[need]})" if need in branches else need
                     for need in step["needs"]) or "nada"


def machine_save(workspace: Workspace, args: dict[str, Any]) -> str:
    """Guarda una versión nueva a partir de pasos con dependencias; el lienzo se coloca por capas."""
    steps = args["pasos"]
    if not isinstance(steps, list) or not steps:
        raise ToolError("Hacen falta los pasos de la máquina.")
    try:
        nodes, edges, labels = templates.canvas(steps)
    except (KeyError, TypeError) as error:
        raise ToolError(f"Paso mal formado: falta {error}.") from error
    nodes, labels = _keep_settings(workspace, str(args["nombre"]), nodes, edges, labels)
    try:
        saved = store.save(workspace, str(args["nombre"]), nodes, edges, str(args.get("objetivo", "")), labels)
    except (store.FlowError, KeyError) as error:
        raise ToolError(str(error)) from error
    return f"Guardada {store.FOLDER}/{saved['id']}.json, versión {saved['version']}."


# Lo que el usuario ajusta en el lienzo y los pasos que escribe AGRO no traen: se conserva al guardar otra versión.
KEPT_SETTINGS = ("timeout", "retries", "target", "config", "options", "prompt", "color", "x", "y")


def _keep_settings(workspace: Workspace, name: str, nodes: list[dict[str, Any]], edges: list[list[str]],
                   labels: dict[str, str]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Si la máquina ya existe, cada bloque que sigue ahí conserva sus ajustes (límite de tiempo, reintentos,
    objetivo, configuración, opciones de un repartidor, posición) y las conexiones, sus etiquetas."""
    try:
        previous = store.read(workspace, name).get("canvas", {})
    except (store.FlowError, OSError, ValueError):
        return nodes, labels
    old = {node.get("id"): node for node in previous.get("nodes", []) if isinstance(node, dict)}
    merged = []
    for node in nodes:
        before = old.get(node["id"])
        if before and before.get("kind") == node.get("kind"):
            node = {**node, **{key: before[key] for key in KEPT_SETTINGS if key in before}}
        merged.append(node)
    wanted = {f"{a}::{b}" for a, b in edges}
    kept = {key: value for key, value in previous.get("labels", {}).items() if key in wanted and key not in labels}
    return merged, {**kept, **labels}


def machine_run(workspace: Workspace, args: dict[str, Any]) -> str:
    from ..flows import runner  # el ejecutor usa al asistente: se importa al usarlo para no hacer un ciclo
    try:
        run = runner.start(str(args["id"]), str(args["peticion"]), ACTIVE_MODE.get())
    except (runner.RunError, store.FlowError) as error:
        raise ToolError(str(error)) from error
    return (f"Ejecución {run['id']} de «{run['name']}» en marcha. El usuario la sigue en Máquinas; "
            f"consulta cómo va con maquina_estado.")


def machine_status(workspace: Workspace, args: dict[str, Any]) -> str:
    from ..flows import runner
    try:
        run = runner.read(str(args["ejecucion"]))
    except runner.RunError as error:
        raise ToolError(str(error)) from error
    lines = [f"«{run['name']}» · {run['status']}"]
    for step in run["steps"]:
        output = f" · {step['output'][:300]}" if step["output"] else ""
        lines.append(f"- {step['title'] or step['kind']}: {step['state']}{output}")
    if run.get("waiting"):
        lines.append("Esperando una decisión del usuario en Máquinas.")
    return "\n".join(lines)


STEP = {"type": "object", "properties": {
    "id": {"type": "string"}, "tipo": {"type": "string"}, "titulo": {"type": "string"},
    "instrucciones": {"type": "string"}, "necesita": {"type": "array", "items": {"type": "string"}},
    "autonomia": {"type": "string", "enum": ["auto", "review", "human"]},
    "quien": {"type": "string", "description": "AGRO (por defecto), «API · <proveedor>» o una cuadrilla: Claude Code, "
                                              "Antigravity, Codex, Hermes, OpenCode"},
    "contexto_limpio": {"type": "boolean",
                        "description": "El paso empieza sin ver lo hablado en la máquina (ojos nuevos)"},
    "rama": {"type": "string", "enum": ["si", "no"],
             "description": "Si depende de una condición: por qué salida de esa condición se llega a este paso"}},
    "required": ["id", "tipo"]}

TOOLS = (
    Tool("maquinas_listar", "Máquinas de trabajo guardadas en el proyecto. Mira aquí antes de improvisar un "
         "proceso: si una encaja con lo que pide el usuario, propónla.", {}, (), Risk.READ, machines_list),
    Tool("maquina_leer", "Pasos, dependencias e instrucciones de una máquina, para seguirla paso a paso.",
         {"id": {"type": "string"}}, ("id",), Risk.READ, machine_read, "id"),
    Tool("maquina_guardar", "Crea o mejora una máquina con pasos y dependencias (sube la versión). Tipos: start, "
         "end, agent, prompt, code, tool, skill, memory, memory_write, review, condition (pregunta de sí o no en "
         "instrucciones; sus pasos siguientes llevan rama), note, merge, parallel. "
         "Lee antes la versión actual y conserva lo que funciona.",
         {"nombre": {"type": "string"}, "objetivo": {"type": "string"}, "pasos": {"type": "array", "items": STEP}},
         ("nombre", "pasos"), Risk.WRITE, machine_save, "nombre"),
    Tool("maquina_ejecutar", "Pone en marcha una máquina guardada con una petición, en segundo plano y con el modo "
         "de permisos actual. Úsala cuando el usuario lo pida o acepte tu propuesta.",
         {"id": {"type": "string"}, "peticion": {"type": "string"}}, ("id", "peticion"), Risk.WRITE,
         machine_run, "id"),
    Tool("maquina_estado", "Cómo va una ejecución de máquina: estado de cada paso y si espera al usuario.",
         {"ejecucion": {"type": "string"}}, ("ejecucion",), Risk.READ, machine_status, "ejecucion"),
)
