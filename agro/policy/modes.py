"""Modos de permiso: qué puede hacer el asistente sin preguntar."""
from __future__ import annotations

from contextvars import ContextVar
from enum import Enum


class Risk(str, Enum):
    READ = "read"            # no cambia nada
    MEMORY = "memory"        # escribe en el cerebro, con versión anterior guardada
    WRITE = "write"          # cambia archivos del proyecto
    EXTERNAL = "external"    # tiene efecto fuera de los archivos del proyecto
    EXPLICIT = "explicit"    # exige permiso del usuario siempre


class Mode(str, Enum):
    READ_ONLY = "read_only"
    ASK = "ask"
    ACCEPT_EDITS = "accept_edits"
    AUTO = "auto"


class Verdict(str, Enum):
    ALLOW = "allow"
    ASK = "ask"
    BLOCK = "block"


ALLOW, ASK, BLOCK = Verdict.ALLOW, Verdict.ASK, Verdict.BLOCK
MATRIX: dict[Mode, dict[Risk, Verdict]] = {
    Mode.READ_ONLY:    {Risk.READ: ALLOW, Risk.MEMORY: BLOCK, Risk.WRITE: BLOCK, Risk.EXTERNAL: BLOCK,
                        Risk.EXPLICIT: BLOCK},
    Mode.ASK:          {Risk.READ: ALLOW, Risk.MEMORY: ALLOW, Risk.WRITE: ASK, Risk.EXTERNAL: ASK, Risk.EXPLICIT: ASK},
    Mode.ACCEPT_EDITS: {Risk.READ: ALLOW, Risk.MEMORY: ALLOW, Risk.WRITE: ALLOW, Risk.EXTERNAL: ASK,
                        Risk.EXPLICIT: ASK},
    Mode.AUTO:         {Risk.READ: ALLOW, Risk.MEMORY: ALLOW, Risk.WRITE: ALLOW, Risk.EXTERNAL: ALLOW,
                        Risk.EXPLICIT: ASK},
}
MODE_NAMES = {Mode.READ_ONLY: "Solo lectura", Mode.ASK: "Preguntar siempre",
              Mode.ACCEPT_EDITS: "Aceptar ediciones", Mode.AUTO: "Automático"}


def verdict(mode: Mode, risk: Risk) -> Verdict:
    return MATRIX[mode][risk]


# Modo de la conversación que está ejecutando una función: lo usan las funciones que delegan en otros arneses
# para darles, como mucho, los mismos permisos.
ACTIVE_MODE: ContextVar[Mode] = ContextVar("active_mode", default=Mode.ASK)
