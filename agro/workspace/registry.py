"""Proyectos abiertos en AGRO y cuál está activo. Se guarda en data/proyectos.json.

AGRO trabaja siempre sobre un proyecto: su carpeta marca el límite de lo que pueden tocar las funciones
y su nombre da el cerebro del proyecto. El primero es el propio AGRO."""
from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

from ..app import atomic
from ..app.config import PROJECT_ROOT, load_settings

HOME_PROJECT = "AGRO"
_lock = threading.Lock()


class RegistryError(ValueError):
    """Operación no válida sobre la lista de proyectos."""


@dataclass(frozen=True)
class Project:
    name: str
    root: str


def _path() -> Path:
    return load_settings().data_dir / "proyectos.json"


def _load() -> dict:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        if data.get("projects"):
            return data
    except (OSError, ValueError):
        pass
    workspace = load_settings().workspace_dir
    name = HOME_PROJECT if workspace.resolve() == PROJECT_ROOT.resolve() else workspace.name
    return {"active": name, "projects": [asdict(Project(name, str(workspace)))]}


def _save(data: dict) -> None:
    _path().parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(_path(), data)


def projects() -> list[Project]:
    return [Project(**item) for item in _load()["projects"]]


def active() -> Project:
    data = _load()
    return next((Project(**item) for item in data["projects"] if item["name"] == data["active"]),
                Project(**data["projects"][0]))


def add(root: str, name: str = "") -> Project:
    folder = Path(root.strip().strip('"')).expanduser()
    if not folder.is_absolute() or not folder.is_dir():
        raise RegistryError(f"No existe la carpeta {root}.")
    with _lock:
        data = _load()
        name = name.strip() or folder.name
        if any(item["name"].lower() == name.lower() for item in data["projects"]):
            raise RegistryError(f"Ya hay un proyecto llamado {name}.")
        data["projects"].append(asdict(Project(name, str(folder.resolve()))))
        data["active"] = name
        _save(data)
    return Project(name, str(folder.resolve()))


def activate(name: str) -> Project:
    with _lock:
        data = _load()
        if not any(item["name"] == name for item in data["projects"]):
            raise RegistryError(f"No hay ningún proyecto llamado {name}.")
        data["active"] = name
        _save(data)
    return active()


def remove(name: str) -> None:
    """Quita el proyecto de la lista. Su carpeta y su cerebro no se tocan."""
    with _lock:
        data = _load()
        remaining = [item for item in data["projects"] if item["name"] != name]
        if len(remaining) == len(data["projects"]):
            raise RegistryError(f"No hay ningún proyecto llamado {name}.")
        if not remaining:
            raise RegistryError("Tiene que quedar al menos un proyecto.")
        data["projects"] = remaining
        if data["active"] == name:
            data["active"] = remaining[0]["name"]
        _save(data)


def branch(root: str) -> str:
    """Rama actual leída de .git/HEAD: sin lanzar git, para no frenar la interfaz."""
    try:
        head = (Path(root) / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: ") else head[:8]
