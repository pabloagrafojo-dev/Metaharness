"""Acceso compartido al cerebro desde el servidor y las funciones del asistente."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .index import BrainIndex
from .pages import slug
from .store import GLOBAL, BrainStore, default_root, project_brain


@lru_cache(maxsize=4)
def _open(root: Path) -> BrainIndex:
    return BrainIndex(BrainStore(root))


def brain_index() -> BrainIndex:
    return _open(default_root())


WINDOWS_DEVICES = {"con", "prn", "aux", "nul", *(f"com{n}" for n in range(10)), *(f"lpt{n}" for n in range(10))}


def project_of(workspace_name: str) -> str:
    name = slug(workspace_name)
    return project_brain(f"{name}-proyecto" if name in WINDOWS_DEVICES else name)


def scope(workspace_name: str, area: str) -> list[str]:
    """Cerebros que abarca una búsqueda: «proyecto», «global» o «todo» (proyecto y global)."""
    project = project_of(workspace_name)
    return {"proyecto": [project], "global": [GLOBAL]}.get(area, [project, GLOBAL])
