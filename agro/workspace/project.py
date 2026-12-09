"""Carpeta de trabajo del proyecto y sus límites."""
from __future__ import annotations

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from .registry import active

PROTECTED_PARTS = {".git", ".ssh", ".gnupg", ".aws", ".env"}
# Secretos por nombre, sin distinguir mayúsculas (en Windows «.ENV» es «.env»). Las plantillas sí se ven.
SECRET_NAMES = re.compile(r"\.env(?!\.(example|sample|template)$).*|.*\.(pem|key|p12|pfx)|id_(rsa|dsa|ecdsa|ed25519).*",
                          re.IGNORECASE)


def _plain(part: str) -> str:
    """Como lo ve Windows: «.git.» o «.env » son «.git» y «.env»."""
    return part.rstrip(" .").lower() or part


def is_protected(parts: tuple[str, ...] | list[str]) -> bool:
    """¿Algún tramo de la ruta es una carpeta protegida o un archivo de secretos? Un «:» (flujos alternativos
    de NTFS, «archivo.key::$DATA») cuenta como protegido: ninguna ruta legítima del proyecto lo lleva."""
    return any(":" in part or _plain(part) in PROTECTED_PARTS or SECRET_NAMES.fullmatch(_plain(part))
               for part in parts)


def internal_roots() -> list[Path]:
    """Carpetas de AGRO que ningún proyecto puede tocar con sus herramientas, aunque el proyecto sea la propia
    carpeta de AGRO: sus datos (autorizaciones, conectores, motor), su cerebro y la llave de la sesión.
    Escribir ahí sería saltarse permisos (autorizar cuadrillas, registrar programas que luego se ejecutan)."""
    from ..app.config import load_settings
    from ..brain.store import default_root
    roots = [load_settings().data_dir, default_root(), default_root().parent / "copias"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "AGRO")
    return [root.resolve() for root in roots]


class WorkspaceError(ValueError):
    """La ruta pedida no se puede usar desde el proyecto."""


@dataclass(frozen=True)
class Workspace:
    name: str
    root: Path

    def resolve(self, relative: str) -> Path:
        """Ruta absoluta dentro del proyecto. Rechaza salidas de la carpeta y rutas protegidas."""
        root = self.root.resolve()
        candidate = (root / relative).resolve()
        if candidate != root and root not in candidate.parents:
            raise WorkspaceError(f"{relative} está fuera de la carpeta del proyecto.")
        if is_protected(Path(relative).parts) or is_protected(candidate.relative_to(root).parts):
            raise WorkspaceError(f"{relative} es una ruta protegida.")
        if any(candidate == inner or inner in candidate.parents for inner in internal_roots()):
            raise WorkspaceError(f"{relative} es parte interna de AGRO (datos, cerebro o llave de sesión); se "
                                 "cambia desde la propia interfaz de AGRO, no con herramientas del proyecto.")
        return candidate

    def relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix() or "."


_pinned: ContextVar[Workspace | None] = ContextVar("pinned_workspace", default=None)


def current_workspace() -> Workspace:
    """El proyecto fijado para este hilo (una máquina en marcha) o, si no hay, el proyecto activo."""
    pinned_workspace = _pinned.get()
    if pinned_workspace is not None:
        return pinned_workspace
    project = active()
    return Workspace(name=project.name, root=Path(project.root))


@contextmanager
def pinned(workspace: Workspace) -> Iterator[Workspace]:
    """Fija el proyecto mientras dura un trabajo en segundo plano, aunque el usuario cambie de proyecto activo."""
    token = _pinned.set(workspace)
    try:
        yield workspace
    finally:
        _pinned.reset(token)
