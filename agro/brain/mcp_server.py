"""El cerebro de AGRO servido por MCP (stdio) para las cuadrillas: Claude Code, Antigravity, Codex, Hermes, OpenCode.

Leen y buscan libremente. Todo lo que escriben entra como propuesta: el usuario la revisa en AGRO antes de que
forme parte del cerebro (especificación 04, «Cerebros y papeles»).

Uso: python -m agro.brain.mcp_server   (variables opcionales: AGRO_MCP_AUTOR, AGRO_PROYECTO)
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from typing import Any

from .pages import TYPES, PageError, new_page
from .search import search
from .service import brain_index, project_of, scope
from .store import GLOBAL, BrainError

PROTOCOL = "2025-06-18"
AUTHOR = os.environ.get("AGRO_MCP_AUTOR", "arnes")


def _project() -> str:
    configured = os.environ.get("AGRO_PROYECTO")
    if configured:
        return configured
    from ..workspace.registry import active

    return active().name


def tool_search(args: dict[str, Any]) -> str:
    hits = search(brain_index(), str(args["consulta"]), scope(_project(), args.get("ambito", "todo")), limit=8)
    return "\n".join(f"- {hit.key} · {hit.title} ({hit.type}): {hit.description}" for hit in hits) or "Sin resultados."


def tool_read(args: dict[str, Any]) -> str:
    key = str(args["id"])
    allowed = scope(_project(), "todo")
    brains = [key.rsplit("/", 1)[0]] if "/" in key else allowed
    if any(brain not in allowed for brain in brains):
        return f"No existe la página {key} en el cerebro global ni en el de este proyecto."
    for brain in brains:
        try:
            page = brain_index().store.read(brain, key.rsplit("/", 1)[-1])
        except BrainError:
            continue
        return f"# {page.title}\n{page.description}\nEnlaces: {', '.join(page.links) or 'ninguno'}\n\n{page.body}"
    return f"No existe la página {key}."


RESERVED_TYPES = {"orden", "agente"}    # las órdenes las lleva AGRO; las fichas de cuadrilla, el usuario


def tool_propose(args: dict[str, Any]) -> str:
    kind = str(args["tipo"])
    if kind in RESERVED_TYPES:
        return (f"Las páginas de tipo {kind} no se proponen desde una cuadrilla: las órdenes las lleva AGRO con su "
                "estado, y las fichas de cuadrilla las decide el usuario. Si algo de ellas está mal, dilo en tu "
                "informe.")
    brain = GLOBAL if args.get("ambito") == "global" else project_of(_project())
    page = new_page(kind, str(args["titulo"]), description=str(args.get("descripcion", "")),
                    body=str(args["contenido"]), links=list(args.get("enlaces", [])), source=AUTHOR)
    store = brain_index().store
    try:
        store.read(brain, page.id)
    except BrainError:
        pass
    else:       # al aceptarla sustituiría una página validada: que el usuario lo vea antes de decidir
        page = replace(page, description=f"⚠ Sustituye la página validada {page.id}. {page.description}".strip())
    store.propose(brain, page, AUTHOR)
    return f"Propuesta {brain}/{page.id} enviada. El usuario la revisará en AGRO."


TOOLS = {
    "brain_search": (tool_search, "Busca en el cerebro de AGRO (palabras y significado).",
                     {"consulta": {"type": "string"},
                      "ambito": {"type": "string", "enum": ["proyecto", "global", "todo"]}},
                     ["consulta"]),
    "brain_read": (tool_read, "Lee una página del cerebro por su id.", {"id": {"type": "string"}}, ["id"]),
    "brain_propose": (tool_propose, "Propone una página nueva. Entra como propuesta hasta que el usuario la acepte.",
                      {"tipo": {"type": "string", "enum": [kind for kind in TYPES if kind not in RESERVED_TYPES]},
                       "titulo": {"type": "string"},
                       "descripcion": {"type": "string"}, "contenido": {"type": "string"},
                       "enlaces": {"type": "array", "items": {"type": "string"}},
                       "ambito": {"type": "string", "enum": ["proyecto", "global"]}},
                      ["tipo", "titulo", "contenido"]),
}


def handle(message: Any) -> dict[str, Any] | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, -32600, "Petición JSON-RPC no válida.")
    method, ident = message.get("method"), message.get("id")
    if "id" not in message:
        return None   # notificación: no lleva respuesta
    if not isinstance(message.get("params", {}), dict):
        return _error(ident, -32602, "Los parámetros van en un objeto.")
    if method == "initialize":
        result: dict[str, Any] = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                                  "serverInfo": {"name": "agro-cerebro", "version": "1.0.0"}}
    elif method == "tools/list":
        result = {"tools": [{"name": name, "description": description,
                             "inputSchema": {"type": "object", "properties": properties, "required": required}}
                            for name, (_, description, properties, required) in TOOLS.items()]}
    elif method == "tools/call":
        result = _call(message.get("params") or {})
    elif method == "ping":
        result = {}
    else:
        return _error(ident, -32601, f"Método desconocido: {method}")
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _error(ident: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}


def _call(params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    if name not in TOOLS:
        return {"content": [{"type": "text", "text": f"Herramienta desconocida: {name}"}], "isError": True}
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        return {"content": [{"type": "text", "text": "Error: los argumentos van en un objeto."}], "isError": True}
    try:
        text = TOOLS[name][0](arguments)
    except (KeyError, PageError, BrainError, ValueError, TypeError) as error:
        return {"content": [{"type": "text", "text": f"Error: {error}"}], "isError": True}
    except Exception as error:      # noqa: BLE001 - un fallo de una herramienta no tumba el servidor
        return {"content": [{"type": "text", "text": f"Error interno: {error}"}], "isError": True}
    return {"content": [{"type": "text", "text": text}]}


def main() -> None:
    # En Windows la consola usaría cp1252: los clientes MCP esperan UTF-8 (tildes, ñ, «·»).
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except ValueError:
            reply = _error(None, -32700, "JSON no válido")
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
