"""Lectura del proyecto activo para la interfaz: árbol de carpetas, archivos y cambios en git.
Todo pasa por los límites de `Workspace`: nada fuera de la carpeta del proyecto ni en rutas protegidas."""
from __future__ import annotations

from typing import Any

from ..policy import audit
from ..policy.audit import AuditEntry
from ..tools import files, git
from ..tools.base import ToolError
from ..tools.files import SKIPPED_PARTS
from ..workspace.project import WorkspaceError, current_workspace
from . import atomic

HIDDEN = SKIPPED_PARTS | {".git", ".ruff_cache", ".pytest_cache", "target"}
MAX_ENTRIES = 500
MAX_READ_BYTES = 1_000_000


def tree(query: dict[str, str]) -> dict[str, Any]:
    workspace = current_workspace()
    try:
        folder = workspace.resolve(query.get("path", "."))
    except WorkspaceError as error:
        raise ValueError(str(error)) from error
    if not folder.is_dir():
        raise ValueError(f"No existe la carpeta {query.get('path', '.')}.")
    listed = []
    for entry in folder.iterdir():
        if entry.name in HIDDEN:
            continue
        try:      # un enlace que sale del proyecto no se enseña (ni rompe el árbol entero)
            listed.append({"name": entry.name, "path": workspace.relative(entry), "dir": entry.is_dir()})
        except (ValueError, OSError):
            continue
    listed.sort(key=lambda item: (not item["dir"], item["name"].lower()))
    return {"path": workspace.relative(folder), "entries": listed[:MAX_ENTRIES], "truncated": len(listed) > MAX_ENTRIES}


def read(query: dict[str, str]) -> dict[str, Any]:
    workspace = current_workspace()
    try:
        path = workspace.resolve(query.get("path", ""))
    except WorkspaceError as error:
        raise ValueError(str(error)) from error
    if not path.is_file():
        raise ValueError(f"No existe el archivo {query.get('path', '')}.")
    if path.stat().st_size > MAX_READ_BYTES:
        raise ValueError("El archivo es demasiado grande para abrirlo aquí.")
    raw = path.read_bytes()
    if b"\0" in raw[:4096]:
        raise ValueError("Es un archivo binario.")
    return {"path": workspace.relative(path), "text": raw.decode("utf-8", errors="replace")}


def changes(query: dict[str, str]) -> dict[str, Any]:
    workspace = current_workspace()
    try:
        return {"status": git.git_status(workspace, {}), "diff": git.git_diff(workspace, {})}
    except ToolError as error:
        return {"status": "", "diff": "", "error": str(error)}


def search(query: dict[str, str]) -> dict[str, Any]:
    text = query.get("q", "").strip()
    if len(text) < 2:
        return {"hits": []}
    found = files.search_text(current_workspace(), {"query": text})
    hits = []
    for line in found.splitlines() if found != "Sin coincidencias." else []:
        path, number, rest = line.split(":", 2)
        hits.append({"path": path, "line": int(number), "text": rest.strip()})
    return {"hits": hits}


def save(payload: dict[str, Any]) -> dict[str, Any]:
    """Guarda lo que el usuario escribe en el editor. Con `create`, solo si el archivo no existe todavía."""
    relative, text = payload.get("path"), payload.get("text")
    if not isinstance(relative, str) or not relative.strip() or not isinstance(text, str):
        raise ValueError("Falta la ruta o el contenido.")
    workspace = current_workspace()
    try:
        path = workspace.resolve(relative)
    except WorkspaceError as error:
        raise ValueError(str(error)) from error
    if payload.get("create") and path.exists():
        raise ValueError(f"Ya existe {relative}.")
    if path.is_dir():
        raise ValueError(f"{relative} es una carpeta.")
    atomic.write_text(path, text, newline="")
    audit.record(AuditEntry("usuario", "editor_guardar", workspace.relative(path), "write", "libre", "usuario",
                            f"{len(text)} caracteres"))
    return {"path": workspace.relative(path)}


def repository(query: dict[str, str]) -> dict[str, Any]:
    workspace = current_workspace()
    try:
        status = git.git_status(workspace, {})
        log = git.git_log(workspace, {"count": 30})
        branches = git.git_branches(workspace, {})
    except ToolError as error:
        return {"error": str(error)}
    # el hash abreviado de git crece con el repositorio: no siempre son 7 caracteres
    commits = []
    for line in log.splitlines():
        if line.strip():
            commit_hash, _, message = line.partition(" ")
            commits.append({"hash": commit_hash, "message": message})
    return {"status": status, "commits": commits, "branches": branches.splitlines()}


def commit(payload: dict[str, Any]) -> dict[str, Any]:
    """Commit hecho por el usuario desde Repositorio (no pasa por los permisos de AGRO: lo decide él)."""
    workspace = current_workspace()
    result = git.git_commit(workspace, {"message": str(payload.get("message", ""))})
    audit.record(AuditEntry("usuario", "git_commit", workspace.name, "write", "libre", "usuario", result))
    return {"result": result, **repository({})}


GET_ROUTES = {"api/project/tree": tree, "api/project/repository": repository, "api/project/file": read,
              "api/project/changes": changes,
              "api/project/search": search}
POST_ROUTES = {"/api/project/save": save, "/api/project/commit": commit}
