"""Ajustes reales de AGRO: rutas en uso y configuración del motor local (data/motor.json)."""
from __future__ import annotations

import re
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from ..brain.service import brain_index
from ..engine import bench, downloads
from ..engine import settings as engine_settings
from ..engine.manager import ENGINE
from . import backup
from .config import load_settings

LIMITS = {"context": (4096, 262144), "reserve_mib": (256, 8192), "threads": (1, 64), "port": (1024, 65535),
          "mtp_tokens": (0, 8), "ubatch": (128, 8192)}
CPU_MASK = re.compile(r"(0x[0-9A-Fa-f]{1,16})?")
SERVER_NAMES = {"llama-server.exe", "llama-server"}


def overview(query: dict[str, str]) -> dict[str, Any]:
    app = load_settings()
    return {"engine": asdict(engine_settings.load()), "engineState": ENGINE.status().as_dict(),
            "measurements": bench.history(), "models": engine_settings.available_models(),
            "paths": {"datos": str(app.data_dir), "cerebro": str(brain_index().store.root),
                      "registroServidor": str(app.data_dir / "servidor.log"),
                      "registroMotor": str(app.data_dir / "motor.log")}}


def save_engine(payload: dict[str, Any]) -> dict[str, Any]:
    """Cambia la configuración del motor. Se aplica la próxima vez que arranque."""
    current = engine_settings.load()
    changes: dict[str, Any] = {}
    for field, (low, high) in LIMITS.items():
        if field in payload:
            value = int(payload[field])
            if not low <= value <= high:
                raise ValueError(f"{field} debe estar entre {low} y {high}.")
            changes[field] = value
    if "mtp" in payload:
        changes["mtp"] = payload["mtp"] is True or str(payload["mtp"]).lower() in ("1", "true", "sí", "si")
    if "moe_cpu_share" in payload:
        share = float(payload["moe_cpu_share"])
        if not 0 <= share <= 1:
            raise ValueError("La parte que calcula la CPU va de 0 a 1.")
        changes["moe_cpu_share"] = share
    if "cpu_mask" in payload:
        mask = str(payload["cpu_mask"] or "").strip()
        if not CPU_MASK.fullmatch(mask):
            raise ValueError("La máscara de núcleos va en hexadecimal, como 0xFFFF, o vacía.")
        changes["cpu_mask"] = mask
    for field in ("server", "model", "vision"):
        if field in payload:
            path = str(payload[field]).strip().strip('"')
            if path and not Path(path).is_file():
                raise ValueError(f"No existe el archivo {path}.")
            if path and field == "server" and Path(path).name.lower() not in SERVER_NAMES:
                raise ValueError("El servidor tiene que ser llama-server (llama-server.exe): AGRO no arranca otros "
                                 "programas como motor.")
            if path and field != "server" and Path(path).suffix.lower() != ".gguf":
                raise ValueError(f"{path} no es un archivo GGUF.")
            if not path and field != "vision":
                raise ValueError(f"Falta la ruta de {field}.")
            changes[field] = path
    if changes.get("model") and changes["model"] != current.model and current.model:
        engine_settings.remember_profile(current)                         # el que se deja guarda lo suyo
        # y el nuevo trae lo suyo. La interfaz manda el formulario entero: un valor igual al de antes es eco del
        # formulario y cede al perfil; uno distinto lo ha cambiado el usuario en esta misma petición y se respeta.
        edited = {key: value for key, value in changes.items() if value != getattr(current, key, None)}
        changes = {**changes, **engine_settings.profile_for(changes["model"]), **edited}
    engine_settings.save(replace(current, **changes))
    return overview({})


def measure(payload: dict[str, Any]) -> dict[str, Any]:
    """Arranca el motor si hace falta y pasa la prueba de velocidad."""
    ENGINE.ensure_ready()
    return bench.run()


def restart_engine(payload: dict[str, Any]) -> dict[str, Any]:
    """Para y vuelve a arrancar el motor propio para aplicar la configuración guardada."""
    ENGINE.stop()
    ENGINE.ensure_ready()
    return overview({})


def start_download(payload: dict[str, Any]) -> dict[str, Any]:
    repo, folder = str(payload.get("repo", "")).strip(), str(payload.get("folder", "")).strip()
    extra = tuple(str(name) for name in payload.get("extra", []) if str(name).endswith(".gguf"))
    downloads.start(repo, folder, extra)
    return {"downloads": downloads.status()}


def make_backup(payload: dict[str, Any]) -> dict[str, Any]:
    made = backup.create()
    return {**backup.listing(), "made": made}


GET_ROUTES = {"api/settings": overview, "api/downloads": lambda query: {"downloads": downloads.status()},
              "api/backups": lambda query: backup.listing()}
POST_ROUTES = {"/api/settings/engine": save_engine, "/api/engine/measure": measure,
               "/api/engine/restart": restart_engine, "/api/downloads/start": start_download,
               "/api/backups/create": make_backup}
