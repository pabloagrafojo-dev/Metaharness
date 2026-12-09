"""Máquinas programadas: arrancan solas a su hora, en su proyecto y con el modo de permisos elegido.

Lo que necesite al usuario (revisiones, permisos, preguntas) espera en Máquinas como cualquier ejecución.
Si el PC estaba apagado a la hora, la máquina arranca una vez al volver, si no han pasado más de 12 horas."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..app.config import load_settings
from ..policy.modes import Mode
from ..workspace.project import Workspace, current_workspace
from . import runner, store

KINDS = ("diaria", "semanal", "cada_horas", "al_cambiar")
MAX_WATCHED_FILES = 5000
UNWATCHED = {"node_modules", "__pycache__", "target", "dist", "build"}
CATCH_UP = timedelta(hours=12)
CHECK_EVERY_S = 30
log = logging.getLogger(__name__)
_lock = threading.Lock()


class ScheduleError(ValueError):
    """La programación no es válida o no existe."""


def entries() -> list[dict[str, Any]]:
    path = _path()
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def save(entry: dict[str, Any]) -> dict[str, Any]:
    """Crea o cambia una programación de una máquina del proyecto activo."""
    workspace = current_workspace()
    flow = store.read(workspace, str(entry.get("flow", "")))
    clean = {"id": str(entry.get("id") or uuid4().hex[:10]), "flow": flow["id"], "name": flow["name"],
             "project": workspace.name, "root": str(workspace.root), "request": str(entry.get("request", "")).strip(),
             "mode": Mode(entry.get("mode", Mode.ASK.value)).value, "kind": str(entry.get("kind", "")),
             "time": str(entry.get("time", "09:00")), "days": sorted({int(day) for day in entry.get("days", [])}),
             "hours": int(entry.get("hours", 0) or 0), "enabled": entry.get("enabled", True) is not False,
             "folder": str(entry.get("folder", "")).strip(), "last_run": None, "seen": None}
    _validate(clean)
    with _lock:
        current = entries()
        previous = next((item for item in current if item["id"] == clean["id"]), None)
        clean["last_run"] = previous["last_run"] if previous else None
        if clean["kind"] == "al_cambiar":
            clean["seen"] = _fingerprint(clean)      # lo que ya hay no cuenta como cambio
        _write([item for item in current if item["id"] != clean["id"]] + [clean])
    return clean


def remove(entry_id: str) -> list[dict[str, Any]]:
    with _lock:
        current = entries()
        if not any(item["id"] == entry_id for item in current):
            raise ScheduleError("No existe esa programación.")
        _write([item for item in current if item["id"] != entry_id])
    return entries()


def due(entry: dict[str, Any], now: datetime) -> bool:
    if not entry["enabled"]:
        return False
    if entry["kind"] == "al_cambiar":
        return _fingerprint(entry) != entry.get("seen")
    last = datetime.fromisoformat(entry["last_run"]) if entry["last_run"] else None
    if entry["kind"] == "cada_horas":
        return last is None or now - last >= timedelta(hours=entry["hours"])
    hour, minute = (int(part) for part in entry["time"].split(":"))
    slot = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if slot > now:
        slot -= timedelta(days=1)
    if entry["kind"] == "semanal" and slot.weekday() not in entry["days"]:
        return False
    return now - slot <= CATCH_UP and (last is None or last < slot)


def tick(now: datetime | None = None) -> list[str]:
    """Arranca las máquinas a las que les toca. Devuelve los ids de ejecución creados."""
    now = now or datetime.now()
    started = []
    with _lock:
        current = entries()
        for entry in current:
            if entry["kind"] == "al_cambiar" and _busy_with_own_run(entry):
                continue
            if not due(entry, now):
                continue
            entry["last_run"] = now.isoformat(timespec="seconds")
            if entry["kind"] == "al_cambiar":
                entry["seen"] = _fingerprint(entry)
            try:
                run = runner.start(entry["flow"], entry["request"], Mode(entry["mode"]),
                                   Workspace(entry["project"], Path(entry["root"])))
                started.append(run["id"])
                entry["run"] = run["id"]
            except (runner.RunError, store.FlowError, OSError) as error:
                log.warning("No arrancó la máquina programada %s: %s", entry["name"], error)
        _write(current)
    return started


def run_forever(stop: threading.Event) -> None:
    while not stop.wait(CHECK_EVERY_S):
        for work, what in ((tick, "las máquinas programadas"), (runner.wake_up, "las máquinas en espera")):
            try:      # el reloj no puede morir por una programación rota, y una no impide la otra
                work()
            except Exception:
                log.exception("Fallo al revisar %s", what)


def _busy_with_own_run(entry: dict[str, Any]) -> bool:
    """Mientras su última ejecución sigue, no se vuelve a disparar; al acabar, lo que ella misma cambió en la
    carpeta se da por visto, para que una máquina que escribe ahí no se dispare a sí misma sin fin."""
    if not entry.get("run"):
        return False
    try:
        status = runner.read(entry["run"])["status"]
    except runner.RunError:
        status = "terminada"
    if status not in (*runner.FINISHED, "interrumpida"):     # una interrumpida no vuelve sola: no bloquea
        return True
    entry["seen"], entry["run"] = _fingerprint(entry), None
    return True


def _watched(entry: dict[str, Any]) -> Path:
    folder = Workspace(entry["project"], Path(entry["root"])).resolve(entry["folder"] or ".")
    if not folder.is_dir():
        raise ScheduleError(f"No existe la carpeta {entry['folder']} en el proyecto.")
    return folder


def _fingerprint(entry: dict[str, Any]) -> str:
    """Huella de la carpeta vigilada: archivos, tamaños y fechas. Cambia si se añade, borra o edita algo."""
    try:
        folder = _watched(entry)
    except ValueError:
        return "sin-carpeta"
    parts = []
    for current, folders, files in os.walk(folder):
        # Las carpetas ocultas (.git, .venv…) y las pesadas no cuentan: antes agotaban el límite sin ver el código.
        folders[:] = sorted(name for name in folders if not name.startswith(".") and name not in UNWATCHED)
        for name in sorted(files):
            if name.startswith(".") or len(parts) >= MAX_WATCHED_FILES:
                continue
            path = Path(current) / name
            try:
                info = path.stat()
            except OSError:      # se borró entre listar y mirar: el siguiente repaso lo verá
                continue
            parts.append(f"{path.relative_to(folder).as_posix()}:{info.st_size}:{int(info.st_mtime)}")
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _validate(entry: dict[str, Any]) -> None:
    if not entry["request"]:
        raise ScheduleError("Escribe la petición con la que arrancará la máquina.")
    if entry["kind"] not in KINDS:
        raise ScheduleError(f"La frecuencia es una de: {', '.join(KINDS)}.")
    if entry["kind"] == "cada_horas" and not 1 <= entry["hours"] <= 168:
        raise ScheduleError("Cada cuántas horas: entre 1 y 168.")
    if entry["kind"] in ("diaria", "semanal"):
        try:
            datetime.strptime(entry["time"], "%H:%M")
        except ValueError as error:
            raise ScheduleError("La hora va como HH:MM.") from error
    if entry["kind"] == "al_cambiar":
        _watched(entry)
    if entry["kind"] == "semanal" and (not entry["days"] or not set(entry["days"]) <= set(range(7))):
        raise ScheduleError("Elige al menos un día de la semana.")


def _path() -> Path:
    return load_settings().data_dir / "programadas.json"


def _write(items: list[dict[str, Any]]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    temporary.replace(path)
