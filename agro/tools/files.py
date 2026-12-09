"""Leer, buscar y cambiar archivos del proyecto."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..policy.modes import Risk
from ..workspace.project import PROTECTED_PARTS, Workspace, WorkspaceError, is_protected
from .base import Tool, ToolError

DEFAULT_LINES = 400
MAX_RESULTS = 100
SEARCHABLE_BYTES = 1_000_000
READABLE_BYTES = 8_000_000
SKIPPED_PARTS = PROTECTED_PARTS | {"node_modules", "__pycache__", ".venv", "models", "data"}


def read_file(workspace: Workspace, args: dict[str, Any]) -> str:
    path = _existing_file(workspace, args["path"])
    if path.stat().st_size > READABLE_BYTES:
        raise ToolError(f"{args['path']} pesa más de {READABLE_BYTES // 1_000_000} MB; busca en él con search_text "
                        "o léelo por otro medio.")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    first = max(1, int(args.get("start_line", 1)))
    chosen = lines[first - 1:first - 1 + int(args.get("max_lines", DEFAULT_LINES))]
    numbered = "\n".join(f"{first + offset}\t{line}" for offset, line in enumerate(chosen))
    return f"{args['path']} (líneas {first} a {first + len(chosen) - 1} de {len(lines)})\n{numbered}"


def list_dir(workspace: Workspace, args: dict[str, Any]) -> str:
    folder = workspace.resolve(args.get("path", "."))
    if not folder.is_dir():
        raise ToolError(f"No existe la carpeta {args.get('path', '.')}.")
    root = workspace.root.resolve()
    entries = sorted(folder.iterdir(), key=lambda entry: (entry.is_file(), entry.name.lower()))
    names = [entry.name + ("/" if entry.is_dir() else "") for entry in entries
             if not is_protected([entry.name]) and _inside(entry, root)]
    return "\n".join(names) or "(carpeta vacía)"


def find_files(workspace: Workspace, args: dict[str, Any]) -> str:
    found = [workspace.relative(path) for path in _project_files(workspace, args["pattern"])]
    return "\n".join(found[:MAX_RESULTS]) or "Sin coincidencias."


def search_text(workspace: Workspace, args: dict[str, Any]) -> str:
    needle = args["query"].lower()
    hits: list[str] = []
    for path in _project_files(workspace, args.get("glob", "**/*")):
        if path.stat().st_size > SEARCHABLE_BYTES:
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        hits += [f"{workspace.relative(path)}:{number}: {line.strip()[:200]}"
                 for number, line in enumerate(lines, 1) if needle in line.lower()]
        if len(hits) >= MAX_RESULTS:
            break
    return "\n".join(hits[:MAX_RESULTS]) or "Sin coincidencias."


def write_file(workspace: Workspace, args: dict[str, Any]) -> str:
    path = workspace.resolve(args["path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(args["content"], encoding="utf-8")
    return f"Escrito {args['path']} ({len(args['content'].splitlines())} líneas)."


def edit_file(workspace: Workspace, args: dict[str, Any]) -> str:
    path = _existing_file(workspace, args["path"])
    text = path.read_text(encoding="utf-8")
    matches = text.count(args["old_text"])
    if matches != 1:
        raise ToolError(f"El fragmento aparece {matches} veces en {args['path']}; debe aparecer exactamente una.")
    path.write_text(text.replace(args["old_text"], args["new_text"]), encoding="utf-8")
    return f"Editado {args['path']}."


def _inside(entry: Path, root: Path) -> bool:
    """Un enlace que apunta fuera del proyecto no se enseña."""
    if not entry.is_symlink():
        return True
    target = entry.resolve()
    return target == root or root in target.parents


def _existing_file(workspace: Workspace, relative: str) -> Path:
    path = workspace.resolve(relative)
    if not path.is_file():
        raise ToolError(f"No existe el archivo {relative}.")
    return path


def _project_files(workspace: Workspace, pattern: str) -> list[Path]:
    """Archivos del proyecto que casan con el patrón, sin carpetas saltadas, secretos ni enlaces que salgan."""
    if not pattern or Path(pattern).is_absolute() or re.match(r"[A-Za-z]:|[\\/]", pattern) \
            or ".." in re.split(r"[\\/]", pattern):
        raise ToolError("El patrón va relativo a la carpeta del proyecto, como **/*.py.")
    root = workspace.root.resolve()
    found = []
    for path in root.glob(pattern):
        parts = path.relative_to(root).parts
        if is_protected(parts) or any(part.lower() in SKIPPED_PARTS for part in parts) or not path.is_file():
            continue
        try:
            workspace.resolve(path.relative_to(root).as_posix())   # un enlace que apunte fuera no cuenta
        except WorkspaceError:
            continue
        found.append(path)
    return sorted(found)


TEXT = {"type": "string"}
NUMBER = {"type": "integer"}
TOOLS = (
    Tool("read_file", "Lee un archivo de texto del proyecto, con números de línea.",
         {"path": TEXT, "start_line": NUMBER, "max_lines": NUMBER}, ("path",), Risk.READ, read_file, "path"),
    Tool("list_dir", "Lista una carpeta del proyecto.", {"path": TEXT}, (), Risk.READ, list_dir, "path"),
    Tool("find_files", "Busca archivos por patrón, por ejemplo **/*.py.",
         {"pattern": TEXT}, ("pattern",), Risk.READ, find_files, "pattern"),
    Tool("search_text", "Busca un texto en los archivos del proyecto, sin distinguir mayúsculas.",
         {"query": TEXT, "glob": TEXT}, ("query",), Risk.READ, search_text, "query"),
    Tool("write_file", "Crea un archivo o sustituye todo su contenido.",
         {"path": TEXT, "content": TEXT}, ("path", "content"), Risk.WRITE, write_file, "path"),
    Tool("edit_file", "Cambia un fragmento exacto y único de un archivo. Lee el archivo antes.",
         {"path": TEXT, "old_text": TEXT, "new_text": TEXT}, ("path", "old_text", "new_text"),
         Risk.WRITE, edit_file, "path"),
)
