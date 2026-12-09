"""Configuración del servidor local, leída del entorno al arrancar."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    engine_url: str
    engine_model: str
    data_dir: Path
    ui_dir: Path
    workspace_dir: Path


def load_settings() -> Settings:
    """El motor por defecto es el llama-server local que sirve Qwen4 en el puerto 8080."""
    return Settings(
        host="127.0.0.1",
        port=int(os.environ.get("AGRO_PORT", "8765")),
        engine_url=os.environ.get("AGRO_ENGINE_URL", "http://127.0.0.1:8080/v1").rstrip("/"),
        engine_model=os.environ.get("AGRO_ENGINE_MODEL", "qwen4-35b-a3b"),
        data_dir=Path(os.environ.get("AGRO_DATA", PROJECT_ROOT / "data")),
        ui_dir=PROJECT_ROOT / "ui",
        workspace_dir=Path(os.environ.get("AGRO_WORKSPACE", PROJECT_ROOT)),
    )
