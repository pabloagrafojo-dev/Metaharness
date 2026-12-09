"""Proyecto propio para cada producto: AGRO no construye productos dentro de su propia carpeta."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..policy.modes import Risk
from ..workspace import registry
from ..workspace.project import Workspace, internal_roots
from .base import Tool, ToolError


def new_project(workspace: Workspace, args: dict[str, Any]) -> str:
    """Crea (si hace falta) la carpeta, la registra como proyecto y lo deja activo. Siempre con el permiso
    explícito del usuario: decide dónde se escribe en su equipo."""
    name = str(args.get("nombre", "")).strip()
    raw = str(args.get("carpeta", "")).strip().strip('"')
    if not name or not raw:
        raise ToolError("Di el nombre del proyecto y su carpeta (ruta completa, p. ej. "
                        "%USERPROFILE%\\Desktop\\juego).")
    folder = Path(os.path.expandvars(raw)).expanduser()
    if not folder.is_absolute():
        raise ToolError("La carpeta va con su ruta completa.")
    folder = folder.resolve()
    home = Path(os.environ.get("USERPROFILE") or Path.home()).resolve()
    if folder == home or home not in folder.parents:
        raise ToolError(f"La carpeta tiene que estar dentro de la carpeta de usuario ({home}), sin ser ella misma.")
    if any(folder == inner or inner in folder.parents or folder in inner.parents for inner in internal_roots()):
        raise ToolError("Esa carpeta es (o contiene) una parte interna de AGRO.")
    for project in registry.projects():
        root = Path(project.root).resolve()
        if folder == root:
            registry.activate(project.name)
            return f"Ya existía el proyecto {project.name} en {root}; queda activo y trabajas ahí."
        if root in folder.parents or folder in root.parents:
            raise ToolError(f"{folder} está dentro del proyecto {project.name} (o lo contiene): cada producto va en "
                            "su propia carpeta, sin anidar.")
    folder.mkdir(parents=True, exist_ok=True)
    try:
        project = registry.add(str(folder), name)
    except registry.RegistryError as error:
        raise ToolError(str(error)) from error
    return (f"Proyecto {project.name} creado en {project.root} y activo: desde el siguiente paso tus funciones "
            "trabajan ahí y su memoria va a su propio cerebro. Si quieres repositorio, `git init` con run_command.")


TOOLS = (
    Tool("proyecto_nuevo", "Crea un proyecto propio para un producto nuevo (un juego, una aplicación, una web) y lo "
         "deja activo. Úsala ANTES de escribir nada de un producto que no sea AGRO: nunca se construye dentro de la "
         "carpeta de AGRO ni se hace commit en su repositorio. Si el usuario dijo dónde lo quiere, esa es la carpeta. "
         "Siempre pide permiso explícito al usuario.",
         {"nombre": {"type": "string"}, "carpeta": {"type": "string", "description": "Ruta completa de la carpeta"}},
         ("nombre", "carpeta"), Risk.EXPLICIT, new_project, "carpeta"),
)
