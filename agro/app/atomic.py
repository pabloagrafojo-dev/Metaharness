"""Escrituras atómicas: el archivo queda entero con lo viejo o entero con lo nuevo, nunca a medias.

Se escribe en un temporal de la misma carpeta y se cambia por el original de un golpe (`os.replace`). Un
cerrojo por ruta evita que dos hilos del servidor escriban el mismo archivo a la vez."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def lock_for(path: Path) -> threading.Lock:
    key = os.path.normcase(str(Path(path).absolute()))
    with _guard:
        return _locks.setdefault(key, threading.Lock())


def write_text(path: Path, text: str, newline: str | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with lock_for(path):
        handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline=newline) as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


def write_json(path: Path, data: Any, indent: int | None = 1, sort_keys: bool = False) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=indent, sort_keys=sort_keys))
