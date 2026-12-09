"""Registro de cada función ejecutada, denegada o bloqueada. Solo se añade, nunca se edita."""
from __future__ import annotations

import re
from dataclasses import astuple, dataclass

from ..app.storage import open_database

# Nombre de campo de secreto seguido de su valor, en texto, JSON («"api_key": "sk-…"»), cabeceras y opciones.
SECRET_FIELD = re.compile(r"""(?ix)
    (["']?(?:api[_-]?key|access[_-]?key|token|password|passwd|pwd|secret|clave|contraseña|authorization)["']?)
    (\s*[=:]\s*|\s+)(?=["']?[^\s"',}]{4})
    (["']?)(?:(?:bearer|basic|token)\s+)?[^\s"',}]+""")
# Opciones de órdenes: --token X, --password=X, -p X no (demasiado general).
SECRET_FLAG = re.compile(r"(?i)(--(?:api[-_]?key|token|password|secret|auth)[= ])(\S+)")
# URLs con usuario y contraseña, y formatos de clave conocidos aunque vayan sueltos.
URL_CREDENTIALS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@")
KNOWN_KEYS = re.compile(r"""(?x)
    \b(?:sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}
    |AIza[0-9A-Za-z_-]{30,}|AKIA[0-9A-Z]{16}|xox[abposr]-[A-Za-z0-9-]{10,}
    |sk-or-v1-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}
    |nvapi-[A-Za-z0-9_-]{20,}|pplx-[A-Za-z0-9]{20,}|r8_[A-Za-z0-9]{20,}|glpat-[A-Za-z0-9_-]{20,}
    |sk_(?:live|test)_[A-Za-z0-9]{16,}|[A-Za-z0-9]{32}\.[A-Za-z0-9]{16}
    |eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})""")
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.DOTALL)
TEXT_LIMIT = 500
SCHEMA = """CREATE TABLE IF NOT EXISTS audit(
    id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, actor TEXT NOT NULL, function TEXT NOT NULL,
    target TEXT NOT NULL, risk TEXT NOT NULL, decision TEXT NOT NULL, approved_by TEXT NOT NULL,
    result TEXT NOT NULL)"""


@dataclass(frozen=True)
class AuditEntry:
    actor: str
    function: str
    target: str
    risk: str
    decision: str        # libre, aprobada, denegada, bloqueada
    approved_by: str     # regla, clic
    result: str


_known_values: set[str] = set()


def never_record(value: str) -> None:
    """Un secreto concreto de esta sesión (el token de la API) que no debe aparecer en ningún registro."""
    if len(value) >= 8:
        _known_values.add(value)


def mask_secrets(text: str) -> str:
    """Tapa los secretos antes de guardar: el registro va a SQLite y a las copias de seguridad."""
    for value in _known_values:
        text = text.replace(value, "***")
    text = PRIVATE_KEY.sub("[clave privada oculta]", text)
    text = URL_CREDENTIALS.sub(r"\1***@", text)
    text = SECRET_FIELD.sub(r"\1\2\3***", text)
    text = SECRET_FLAG.sub(r"\1***", text)
    text = KNOWN_KEYS.sub("***", text)
    return text[:TEXT_LIMIT]


def record(entry: AuditEntry) -> None:
    safe = AuditEntry(*(mask_secrets(str(value)) for value in astuple(entry)))
    with open_database() as db:
        db.execute(SCHEMA)
        db.execute("INSERT INTO audit(actor,function,target,risk,decision,approved_by,result) "
                   "VALUES(?,?,?,?,?,?,?)", astuple(safe))


def recent(limit: int = 100) -> list[dict[str, str]]:
    with open_database() as db:
        db.execute(SCHEMA)
        rows = db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]
