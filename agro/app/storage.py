"""Base de datos local de la aplicación."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager

from .config import load_settings


@contextmanager
def open_database() -> Iterator[sqlite3.Connection]:
    """Abre la base de datos y confirma los cambios al salir sin error."""
    folder = load_settings().data_dir
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "studio.sqlite", timeout=15)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")   # lectores y escritor a la vez sin «database is locked»
        with db:
            yield db
