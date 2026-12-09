"""Copias de seguridad del cerebro y de los datos de AGRO, en un ZIP con fecha.

Se copian el cerebro (sin su índice, que se reconstruye) y los datos propios: ajustes, conversaciones,
máquinas en marcha y programadas, mediciones. Quedan fuera los registros y las cachés de la ventana.
Las claves de API no están en ninguna de estas carpetas (viven en el Administrador de credenciales)."""
from __future__ import annotations

import logging
import os
import sqlite3
import tempfile
import time
import zipfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from ..brain.store import default_root
from .config import load_settings

DATA_SKIPPED = {"webview", "ventana"}
DATA_SUFFIXES = {".json", ".jsonl", ".sqlite"}
BRAIN_SKIPPED = {"_indice"}
DAILY = timedelta(hours=24)
log = logging.getLogger(__name__)


def folder() -> Path:
    return default_root().parent / "copias"


def create() -> dict[str, Any]:
    target = folder() / f"agro-{datetime.now():%Y%m%d-%H%M%S}.zip"
    while target.exists():      # dos copias en el mismo segundo: la segunda espera al siguiente
        time.sleep(0.2)
        target = folder() / f"agro-{datetime.now():%Y%m%d-%H%M%S}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".partial")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in _files(default_root(), lambda part: part in BRAIN_SKIPPED):
            archive.write(path, f"cerebro/{path.relative_to(default_root()).as_posix()}")
        data = load_settings().data_dir
        for path in _files(data, lambda part: part in DATA_SKIPPED):
            if path.suffix in DATA_SUFFIXES:
                _add(archive, path, f"datos/{path.relative_to(data).as_posix()}")
    temporary.replace(target)
    return _describe(target)


def listing() -> dict[str, Any]:
    copies = sorted(folder().glob("agro-*.zip"), reverse=True) if folder().is_dir() else []
    described = []
    for path in copies:
        try:
            described.append(_describe(path))
        except ValueError:      # un zip con otro nombre en la carpeta no rompe la lista
            continue
    return {"folder": str(folder()), "copies": described, "bytes": sum(item["bytes"] for item in described)}


def _add(archive: zipfile.ZipFile, path: Path, name: str) -> None:
    """Las bases SQLite se copian con su API de copia: copiar el archivo en uso puede dar una copia rota."""
    if path.suffix != ".sqlite":
        archive.write(path, name)
        return
    with tempfile.TemporaryDirectory() as scratch:
        snapshot = Path(scratch) / path.name
        with closing(sqlite3.connect(path, timeout=15)) as source, closing(sqlite3.connect(snapshot)) as copy:
            source.backup(copy, pages=256, sleep=0.01)     # por tandas: quien escribe no espera a la copia entera
        archive.write(snapshot, name)


def daily(delay_s: float = 0) -> None:
    """Al arrancar (después de un rato, para no competir con la preparación del cerebro): hace una copia si la
    última tiene más de un día. Nunca borra copias antiguas: eso lo decide el usuario con «prune»."""
    if delay_s:
        time.sleep(delay_s)
    copies = listing()["copies"]
    if copies and datetime.now() - datetime.fromisoformat(copies[0]["at"]) < DAILY:
        return
    try:
        made = create()
        log.info("Copia de seguridad diaria: %s", made["name"])
    except OSError as error:
        log.warning("No se pudo hacer la copia de seguridad diaria: %s", error)


def prune(keep: int) -> dict[str, Any]:
    """Deja solo las `keep` copias más recientes (lo pide el usuario desde Ajustes; nunca automático)."""
    if keep < 1:
        raise ValueError("Hay que conservar al menos una copia.")
    copies = sorted(folder().glob("agro-*.zip"), reverse=True) if folder().is_dir() else []
    for path in copies[keep:]:
        path.unlink(missing_ok=True)
    return listing()


def _files(root: Path, skipped) -> list[Path]:
    """Recorre sin entrar en las carpetas saltadas (las cachés de la ventana tienen miles de archivos)."""
    if not root.is_dir():
        return []
    found = []
    for folder_path, folders, names in os.walk(root):
        folders[:] = sorted(name for name in folders if not skipped(name))
        found += [Path(folder_path) / name for name in sorted(names)]
    return [path for path in found if path.is_file()]


def _describe(path: Path) -> dict[str, Any]:
    stamp = datetime.strptime(path.stem.removeprefix("agro-"), "%Y%m%d-%H%M%S")
    return {"name": path.name, "at": stamp.isoformat(timespec="seconds"), "bytes": path.stat().st_size}
