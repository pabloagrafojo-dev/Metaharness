"""Perfil del dueño de esta instalación: de momento, cómo se llama. Vive en data/perfil.json.

El código y la semilla hablan de «el usuario»; el nombre real solo entra en lo que se le dice al modelo, para que
AGRO llame a cada uno por su nombre."""
from __future__ import annotations

import json
from typing import Any

from . import atomic
from .config import load_settings

FILE = "perfil.json"
MAX_NAME = 60


def owner_name() -> str:
    try:
        data = json.loads((load_settings().data_dir / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    name = data.get("nombre", "") if isinstance(data, dict) else ""
    return name.strip()[:MAX_NAME] if isinstance(name, str) else ""


def set_owner_name(name: str) -> str:
    clean = " ".join(str(name).split())[:MAX_NAME]
    path = load_settings().data_dir / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, {"nombre": clean})
    return clean


def overview(query: dict[str, str]) -> dict[str, Any]:
    return {"nombre": owner_name()}


def save(payload: dict[str, Any]) -> dict[str, Any]:
    return {"nombre": set_owner_name(str(payload.get("nombre", "")))}


GET_ROUTES = {"api/profile": overview}
POST_ROUTES = {"/api/profile/save": save}
