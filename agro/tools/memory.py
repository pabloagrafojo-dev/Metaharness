"""Funciones del cerebro: buscar, leer y guardar conocimiento duradero."""
from __future__ import annotations

import json
from typing import Any

from ..brain import doubts
from ..brain.pages import TYPES, PageError, new_page
from ..brain.search import search
from ..brain.service import brain_index, project_of, scope
from ..brain.store import GLOBAL, BrainError
from ..policy.modes import Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError

AREAS = ["proyecto", "global", "todo"]


def memory_search(workspace: Workspace, args: dict[str, Any]) -> str:
    hits = search(brain_index(), args["consulta"], scope(workspace.name, args.get("ambito", "todo")),
                  limit=min(int(args.get("limite", 6)), 15))
    if not hits:
        return "No hay nada en el cerebro sobre eso."
    brain_index().count_use([hit.key for hit in hits])
    return "\n".join(f"- {hit.key} · {hit.title} ({hit.type}): {hit.description}" for hit in hits)


def memory_read(workspace: Workspace, args: dict[str, Any]) -> str:
    key = str(args["id"])
    allowed = scope(workspace.name, "todo")
    brains = [key.rsplit("/", 1)[0]] if "/" in key else allowed
    if any(brain not in allowed for brain in brains):     # el cerebro de otro proyecto no se lee desde aquí
        raise ToolError(f"No existe la página {key} en el cerebro global ni en el de este proyecto.")
    page_id = key.rsplit("/", 1)[-1]
    store = brain_index().store
    for brain in brains:
        try:
            page = store.read(brain, page_id)
        except BrainError:
            continue
        links = ", ".join(page.links) or "ninguno"
        return f"# {page.title}\n{page.description}\nEnlaces: {links}\n\n{page.body}"
    raise ToolError(f"No existe la página {key}. Búscala primero con memoria_buscar.")


def memory_save(workspace: Workspace, args: dict[str, Any]) -> str:
    brain = GLOBAL if args.get("ambito") == "global" else project_of(workspace.name)
    try:
        page = new_page(args["tipo"], args["titulo"], description=args.get("descripcion", ""),
                        body=args["contenido"], tags=list(args.get("etiquetas", [])),
                        links=list(args.get("enlaces", [])), source=args.get("fuente", ""))
        state, _ = brain_index().store.save(brain, page, author="asistente")
    except (PageError, BrainError) as error:
        raise ToolError(str(error)) from error
    brain_index().fresh()
    if state == "propuesta":
        return f"Guardada como propuesta {brain}/{page.id}: el usuario la revisará antes de darla por buena."
    return f"Guardada {brain}/{page.id}."


EXPORT_FOLDERS = {"claude": (".claude/skills",), "agentes": (".agents/skills",),
                  "ambos": (".claude/skills", ".agents/skills")}


def skill_export(workspace: Workspace, args: dict[str, Any]) -> str:
    """Escribe una skill del cerebro como SKILL.md (formato abierto Agent Skills) para que la usen las cuadrillas."""
    key = str(args["id"])
    page_id = key.rsplit("/", 1)[-1]
    allowed = scope(workspace.name, "todo")
    brains = [key.rsplit("/", 1)[0]] if "/" in key else allowed
    if any(brain not in allowed for brain in brains):
        raise ToolError("Esa skill es de otro proyecto; desde aquí solo se exportan las del cerebro global y las "
                        "de este proyecto.")
    page = None
    for brain in brains:
        try:
            page = brain_index().store.read(brain, page_id)
            break
        except BrainError:
            continue
    if page is None or page.type != "skill":
        raise ToolError(f"No hay una skill {key} en el cerebro.")
    folders = EXPORT_FOLDERS.get(str(args.get("destino", "ambos")))
    if folders is None:
        raise ToolError("El destino es claude, agentes o ambos.")
    name = page.id.removeprefix("skill-")[:64]
    description = (page.description or page.title).replace("\n", " ")[:1024]
    # Entre comillas dobles (JSON es YAML válido): una descripción con «: » rompería el YAML sin comillas.
    header = f"---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n"
    text = (f"{header}# {page.title}\n\n{page.body.strip()}\n\nCopiada del cerebro de AGRO (página {page.id}). "
            "Las páginas que cita están en ese cerebro, accesible por el servidor MCP agro-cerebro.\n")
    written = []
    for folder in folders:
        path = workspace.resolve(f"{folder}/{name}/SKILL.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(workspace.relative(path))
    return "Exportada en " + ", ".join(written) + "."


def doubt_add(workspace: Workspace, args: dict[str, Any]) -> str:
    try:
        page = doubts.add(brain_index().store, project_of(workspace.name), str(args["pregunta"]),
                          str(args.get("contexto", "")), str(args.get("por_que", "")))
    except (PageError, BrainError) as error:
        raise ToolError(str(error)) from error
    brain_index().fresh()
    return f"Duda anotada ({page.id}). El usuario la verá en Inicio y la contestará cuando pueda; sigue con lo demás."


TOOLS = (
    Tool("memoria_buscar",
         "Busca en el cerebro compartido (palabras y significado). Úsala antes de empezar una tarea, "
         "cuando el usuario mencione algo ya hablado y antes de guardar, para no duplicar.",
         {"consulta": {"type": "string"}, "ambito": {"type": "string", "enum": AREAS},
          "limite": {"type": "integer"}}, ("consulta",), Risk.READ, memory_search, "consulta"),
    Tool("memoria_leer", "Lee una página del cerebro por su id (tal como la da memoria_buscar).",
         {"id": {"type": "string"}}, ("id",), Risk.READ, memory_read, "id"),
    Tool("memoria_guardar",
         "Guarda conocimiento duradero: una idea por página, escrita para que otro agente la aplique sin "
         "contexto. Decisiones y preferencias quedan como propuesta hasta que el usuario las valide. "
         "Enlaza las páginas relacionadas por su id. No guardes secretos ni datos de un solo uso.",
         {"tipo": {"type": "string", "enum": list(TYPES)}, "titulo": {"type": "string"},
          "descripcion": {"type": "string"}, "contenido": {"type": "string"},
          "etiquetas": {"type": "array", "items": {"type": "string"}},
          "enlaces": {"type": "array", "items": {"type": "string"}},
          "ambito": {"type": "string", "enum": ["proyecto", "global"]}, "fuente": {"type": "string"}},
         ("tipo", "titulo", "contenido"), Risk.MEMORY, memory_save, "titulo"),
    Tool("exportar_skill", "Copia una skill del cerebro como SKILL.md en el proyecto para que la usen las "
         "cuadrillas: claude (.claude/skills, Claude Code), agentes (.agents/skills, Codex y Antigravity) o ambos.",
         {"id": {"type": "string"}, "destino": {"type": "string", "enum": ["claude", "agentes", "ambos"]}},
         ("id",), Risk.WRITE, skill_export, "id"),
    Tool("anotar_duda", "Anota una duda para el usuario sin interrumpirle: algo que no sabes, no puedes averiguar y "
         "no corre prisa (si bloquea el trabajo, usa preguntar_al_usuario). Él la contesta en Inicio y la respuesta "
         "queda en el cerebro.",
         {"pregunta": {"type": "string"}, "contexto": {"type": "string"}, "por_que": {"type": "string"}},
         ("pregunta",), Risk.MEMORY, doubt_add, "pregunta"),
)
