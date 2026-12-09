"""Conversaciones del asistente guardadas en disco."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from ..app.storage import open_database
from ..policy.modes import Mode
from . import images

SCHEMA = """CREATE TABLE IF NOT EXISTS sessions(
    id TEXT PRIMARY KEY, mode TEXT NOT NULL, messages TEXT NOT NULL, pending TEXT NOT NULL,
    updated TEXT DEFAULT CURRENT_TIMESTAMP, allowed TEXT NOT NULL DEFAULT '[]', tasks TEXT NOT NULL DEFAULT '[]',
    attachments TEXT NOT NULL DEFAULT '[]')"""
ADDED_COLUMNS = ("allowed", "tasks", "attachments")   # columnas que no existían en las primeras bases
STORED_IMAGES = images.KEEP_LAST   # al modelo solo le llegan las últimas: guardar más solo engorda la base
_schema_lock = threading.Lock()


@dataclass
class Session:
    id: str
    mode: Mode
    messages: list[dict[str, Any]] = field(default_factory=list)
    pending: list[dict[str, Any]] = field(default_factory=list)   # llamadas del modelo aún sin resolver
    allowed: list[str] = field(default_factory=list)   # funciones que el usuario permitió para toda la conversación
    tasks: list[dict[str, str]] = field(default_factory=list)   # lista de tareas que AGRO enseña al usuario
    attachments: list[dict[str, Any]] = field(default_factory=list)   # imágenes que entran tras los resultados


# Conversación en la que corre la función actual, para las funciones que tocan su estado (la lista de tareas).
ACTIVE_SESSION: ContextVar[Session | None] = ContextVar("active_session", default=None)


def create(mode: Mode, wanted_id: str | None = None) -> Session:
    """Conversación nueva. La interfaz puede dar el id para seguir su progreso desde el primer mensaje."""
    valid = wanted_id is not None and re.fullmatch(r"[0-9a-f]{32}", wanted_id) is not None
    return Session(id=wanted_id if valid else uuid4().hex, mode=mode)


def load(session_id: str) -> Session | None:
    with open_database() as db:
        _prepare(db)
        row = db.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
    if row is None:
        return None
    return Session(row["id"], Mode(row["mode"]), json.loads(row["messages"]), json.loads(row["pending"]),
                   json.loads(row["allowed"]), json.loads(row["tasks"]), json.loads(row["attachments"]))


def save(session: Session) -> None:
    """Guarda la conversación. Las capturas antiguas quedan como su nota de texto: si no, cada captura de
    pantalla (cientos de KB en base64) se quedaría para siempre en la base."""
    session.messages = images.only_recent(session.messages, STORED_IMAGES)
    values = (session.id, session.mode.value, json.dumps(session.messages), json.dumps(session.pending),
              json.dumps(session.allowed), json.dumps(session.tasks), json.dumps(session.attachments))
    with open_database() as db:
        _prepare(db)
        db.execute("INSERT INTO sessions(id,mode,messages,pending,allowed,tasks,attachments) VALUES(?,?,?,?,?,?,?) "
                   "ON CONFLICT(id) DO UPDATE SET mode=excluded.mode, messages=excluded.messages, "
                   "pending=excluded.pending, allowed=excluded.allowed, tasks=excluded.tasks, "
                   "attachments=excluded.attachments, updated=CURRENT_TIMESTAMP", values)


def delete(session_id: str) -> None:
    with open_database() as db:
        _prepare(db)
        db.execute("DELETE FROM sessions WHERE id=?", (session_id,))


def _prepare(db) -> None:
    """Crea la tabla y añade las columnas nuevas a las bases creadas antes de que existieran. Con cerrojo: dos
    hilos a la vez intentarían añadir la misma columna."""
    with _schema_lock:
        db.execute(SCHEMA)
        columns = {row[1] for row in db.execute("PRAGMA table_info(sessions)")}
        for column in ADDED_COLUMNS:
            if column not in columns:
                try:
                    db.execute(f"ALTER TABLE sessions ADD COLUMN {column} TEXT NOT NULL DEFAULT '[]'")
                except sqlite3.OperationalError as error:     # otro proceso la añadió a la vez
                    if "duplicate column" not in str(error).lower():
                        raise
