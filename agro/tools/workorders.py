"""Funciones de las órdenes de trabajo: el ciclo construir → revisar → verificar → corregir entre cuadrillas."""
from __future__ import annotations

from typing import Any

from ..harnesses import crews, workorders
from ..policy.modes import ACTIVE_MODE, Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError
from .crews import DEFAULT_TIMEOUT_S, MAX_TIMEOUT_S, in_parallel

ACTIONS = ("abrir", "ver", "entregar", "veredicto", "cerrar")


def order(workspace: Workspace, args: dict[str, Any]) -> str:
    action = str(args.get("accion", ""))
    try:
        if action == "abrir":
            page = workorders.open_order(workspace.name, str(args["titulo"]), str(args.get("objetivo", "")),
                                         str(args.get("terminado_cuando", "")), str(args.get("archivos", "")))
            return (f"Orden abierta: {page.id}. Siguiente: orden_encargar con fase «construir» (Claude Code para lo "
                    "difícil, o deja que AGRO elija).")
        order_id = str(args.get("orden", ""))
        if action == "ver":
            return workorders.show(workspace.name, order_id)
        if action == "entregar":
            return workorders.deliver(workspace.name, order_id, str(args.get("texto", "")))
        if action == "veredicto":
            return workorders.verdict(workspace.name, order_id, str(args.get("decision", "")),
                                      str(args.get("texto", "")), workspace.root)
        if action == "cerrar":
            return workorders.close(workspace.name, order_id, str(args.get("texto", "")))
    except (KeyError, workorders.OrderError) as error:
        raise ToolError(str(error)) from error
    raise ToolError(f"Acción desconocida: {action}. Hay: {', '.join(ACTIONS)}.")


def assign(workspace: Workspace, args: dict[str, Any]) -> str:
    timeout = min(int(args.get("limite_s", DEFAULT_TIMEOUT_S)), MAX_TIMEOUT_S)
    mode, order_id, phase = ACTIVE_MODE.get(), str(args["orden"]), str(args["fase"])
    crew, notes = str(args.get("cuadrilla", "")), str(args.get("indicaciones", ""))

    def work() -> str:
        try:
            return workorders.assign(workspace.name, order_id, phase, workspace.root, mode, timeout, crew, notes)
        except (workorders.OrderError, crews.CrewError) as error:
            raise ToolError(str(error)) from error
    if not args.get("en_paralelo"):
        return work()
    if crew == crews.LOCAL:
        raise ToolError("Lo que haces tú no va en paralelo: «en_paralelo» es para encargos a otras cuadrillas.")
    try:
        scope = workorders.scope_of(workspace.name, order_id)
    except workorders.OrderError as error:
        raise ToolError(str(error)) from error
    return in_parallel(workspace, f"{phase} de {order_id}" + (f" ({crew})" if crew else ""), work, scope,
                       builds=phase != "revisar")


TOOLS = (
    Tool("orden_de_trabajo", "Órdenes de trabajo del proyecto, guardadas en su cerebro y compartidas por todas las "
         "cuadrillas. «abrir» (titulo, objetivo, terminado_cuando, archivos), «ver», «entregar» (si la construiste "
         "tú; texto: qué cambiaste y cómo lo comprobaste), «veredicto» (decision: aceptar, devolver o "
         "preguntar_al_usuario; texto: lo que comprobaste tú y qué hay que corregir, o la decisión que necesitas de "
         "El usuario: se le anota sin pararle y sigues con lo demás) y «cerrar» (texto: resumen). Da el veredicto solo "
         "después de comprobarlo tú.",
         {"accion": {"type": "string", "enum": list(ACTIONS)}, "orden": {"type": "string"},
          "titulo": {"type": "string"}, "objetivo": {"type": "string"}, "terminado_cuando": {"type": "string"},
          "archivos": {"type": "string"}, "decision": {"type": "string", "enum": list(workorders.VERDICTS)},
          "texto": {"type": "string"}}, ("accion",), Risk.MEMORY, order, "orden"),
    Tool("orden_encargar", "Encarga una fase de una orden de trabajo. «construir»: quien carga con la tarea (Claude "
         "Code para lo difícil). «revisar»: otra cuadrilla audita en Solo lectura y propone (Antigravity; si no "
         "tiene cupo, Codex u otra); nunca quien escribió. «corregir»: vuelve a quien construyó, con el veredicto. "
         "Cuadrilla «AGRO»: trabajas como arquitecto y desarrollador full stack. Elige según el "
         "proyecto. Todo queda en el historial de la orden y en el registro de obra. «en_paralelo»: vuelve "
         "enseguida y la cuadrilla trabaja mientras tú lanzas otras órdenes o revisiones; su resultado te llega "
         "solo. Dos construcciones a la vez solo si sus «Archivos» no se pisan.",
         {"orden": {"type": "string"}, "fase": {"type": "string", "enum": list(workorders.PHASES)},
          "cuadrilla": {"type": "string", "enum": [*crews.CREWS, crews.LOCAL]}, "indicaciones": {"type": "string"},
          "limite_s": {"type": "integer"}, "en_paralelo": {"type": "boolean"}},
         ("orden", "fase"), Risk.EXTERNAL, assign, "orden"),
)
