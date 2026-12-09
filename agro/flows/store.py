"""Máquinas de trabajo guardadas: un JSON por flujo en la carpeta `flujos/` del proyecto (especificación 05).

El archivo guarda el lienzo tal cual (para volver a dibujarlo) y los pasos con sus dependencias (lo que lee
el asistente y ejecutará el motor de flujos)."""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any

from ..app import atomic
from ..brain.pages import slug
from ..workspace.project import Workspace

FOLDER = "flujos"
API_PREFIX = "API · "      # «API · DeepSeek»: AGRO con ese proveedor en lugar del modelo principal
MAX_NODES = 120


class FlowError(ValueError):
    """La máquina no se puede guardar o no existe."""


def folder(workspace: Workspace) -> Path:
    return workspace.root / FOLDER


def list_flows(workspace: Workspace) -> list[dict[str, Any]]:
    found = []
    for path in sorted(folder(workspace).glob("*.json")) if folder(workspace).is_dir() else []:
        try:
            flow = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        found.append({"id": flow.get("id", path.stem), "name": flow.get("name", path.stem),
                      "version": flow.get("version", 1), "steps": len(flow.get("steps", [])),
                      "updated": flow.get("updated", "")})
    return found


def read(workspace: Workspace, flow_id: str) -> dict[str, Any]:
    path = folder(workspace) / f"{slug(flow_id)}.json"
    if not path.is_file():
        raise FlowError(f"No existe la máquina {flow_id}.")
    return json.loads(path.read_text(encoding="utf-8"))


def save(workspace: Workspace, name: str, nodes: list[dict], edges: list[list[str]], goal: str = "",
         labels: dict[str, str] | None = None) -> dict:
    """`labels` son las etiquetas de las conexiones («origen::destino»). Las salidas de una condición se
    etiquetan «Sí» y «No»."""
    if not name.strip():
        raise FlowError("La máquina necesita un nombre.")
    labels = {str(key): str(value) for key, value in (labels or {}).items()}
    steps = _steps(nodes, edges, labels)
    flow_id = slug(name)
    path = folder(workspace) / f"{flow_id}.json"
    previous = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    flow = {"id": flow_id, "version": int(previous.get("version", 0)) + 1, "name": name.strip(), "goal": goal,
            "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "steps": steps,
            "canvas": {"nodes": [_clean_node(node) for node in nodes], "edges": edges, "labels": labels}}
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, flow)
    return flow


def _clean_node(node: dict[str, Any]) -> dict[str, Any]:
    """Posición siempre numérica y color solo hexadecimal: el lienzo los pinta en estilos y SVG."""
    clean = dict(node)
    for axis in ("x", "y"):
        try:
            value = float(node.get(axis, 0))
        except (TypeError, ValueError):
            value = 0.0
        clean[axis] = value if math.isfinite(value) else 0.0
    if "color" in clean and not re.fullmatch(r"#[0-9A-Fa-f]{3,8}", str(clean["color"])):
        clean.pop("color")
    return clean


def branch(label: str) -> str:
    """«Sí», «si», «yes» → «si»; «No» → «no»; cualquier otra cosa → vacío."""
    word = label.strip().lower().rstrip(".!")
    return {"sí": "si", "si": "si", "yes": "si", "no": "no"}.get(word, "")


def _steps(nodes: list[dict], edges: list[list[str]], labels: dict[str, str]) -> list[dict[str, Any]]:
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_NODES or not isinstance(edges, list):
        raise FlowError(f"Una máquina tiene entre 1 y {MAX_NODES} bloques.")
    needs: dict[str, list[str]] = {}
    for node in nodes:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or not isinstance(node.get("kind"), str):
            raise FlowError("Hay un bloque sin identificador o sin tipo.")
        if node["id"] in needs:
            raise FlowError(f"Bloque repetido: {node['id']}.")
        needs[node["id"]] = []
    for edge in edges:
        if not (isinstance(edge, list) and len(edge) == 2 and all(end in needs for end in edge)):
            raise FlowError("Hay una conexión con un bloque que no existe.")
        needs[edge[1]].append(edge[0])
    try:
        order = list(TopologicalSorter({key: set(value) for key, value in needs.items()}).static_order())
    except CycleError as error:
        raise FlowError("La máquina tiene un ciclo: un paso acabaría esperándose a sí mismo.") from error
    by_id = {node["id"]: node for node in nodes}
    when: dict[str, dict[str, str]] = {key: {} for key in needs}
    options: dict[str, set[str]] = {}
    for source, target in edges:
        kind, title = by_id[source]["kind"], by_id[source].get("title") or source
        label = labels.get(f"{source}::{target}", "").strip()
        if kind == "condition":
            chosen = branch(label)
            if not chosen:
                raise FlowError(f"Etiqueta con «Sí» o «No» cada salida de la condición «{title}» (doble clic en la "
                                "conexión).")
            when[target][source] = chosen
        elif kind == "router":
            if not label:
                raise FlowError(f"Pon nombre a cada salida del enrutador «{title}» (doble clic en la conexión): es "
                                "la opción que elegirá AGRO.")
            when[target][source] = label.lower()
            options.setdefault(source, set()).add(label.lower())
    return [{"id": key, "kind": by_id[key]["kind"], "title": str(by_id[key].get("title", "")),
             "needs": needs[key], "when": when[key], "autonomy": by_id[key].get("autonomy", "review"),
             "executor": _executor(by_id[key]), "timeout": _bounded(by_id[key].get("timeout"), 1, 86_400, 600),
             "retries": _bounded(by_id[key].get("retries"), 0, 10, 0), "prompt": _prompt(by_id[key]),
             "fresh": by_id[key].get("fresh") is True, "options": sorted(options.get(key, set())),
             "target": str(by_id[key].get("target", "")),
             "instructions": str(by_id[key].get("instructions", ""))} for key in order]


def executors() -> tuple[str, ...]:
    """AGRO y las cuadrillas que conoce AGRO: una sola lista, la de crews.CREWS."""
    from ..harnesses.crews import CREWS, LOCAL
    return (LOCAL, *CREWS)


def _executor(node: dict[str, Any]) -> str:
    """Quién hace el paso: AGRO o una cuadrilla. Los nombres antiguos del prototipo (Planner, QA…) son AGRO;
    un nombre parecido a una cuadrilla pero mal escrito no se cambia en silencio por AGRO: es un error."""
    agent = str(node.get("agent", "")).strip()
    if agent in executors() or agent.startswith(API_PREFIX):
        return agent
    for known in executors():
        if agent.lower().replace(" ", "") == known.lower().replace(" ", ""):
            return known
    return "AGRO"


def _prompt(node: dict[str, Any]) -> dict[str, Any]:
    """Diseño del prompt de un bloque Prompt: sistema, plantilla con variables, formato y si lleva memoria."""
    config = node.get("config") if node.get("kind") == "prompt" and isinstance(node.get("config"), dict) else {}
    return {"system": str(config.get("systemPrompt", "")), "template": str(config.get("userTemplate", "")),
            "format": str(config.get("responseFormat", "")),
            "memory": "memory" in (config.get("contextSources") or [])} if config else {}


def _bounded(value: Any, low: int, high: int, default: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default
