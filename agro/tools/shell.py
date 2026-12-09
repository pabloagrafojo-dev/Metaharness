"""Ejecutar órdenes en la carpeta del proyecto, con límite de tiempo."""
from __future__ import annotations

import subprocess
import sys
from typing import Any

from ..app import processes
from ..policy.modes import Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError

DEFAULT_TIMEOUT_S = 60
MAX_TIMEOUT_S = 300
OUTPUT_LIMIT = 12_000
# PowerShell devuelve el código de la ÚLTIMA orden: «pytest ...; Set-Location ..» da 0 aunque fallen las pruebas.
CHAINED_WARNING = (" (ojo: son varias órdenes seguidas y este código es solo el de la última; juzga por la salida, "
                   "o lanza las pruebas en una orden aparte)")


def run_command(workspace: Workspace, args: dict[str, Any]) -> str:
    timeout = max(1, min(int(args.get("timeout_s", DEFAULT_TIMEOUT_S)), MAX_TIMEOUT_S))
    try:
        done = processes.run_tree(_shell(str(args["command"])), timeout, cwd=workspace.root)
    except subprocess.TimeoutExpired as error:
        raise ToolError(f"La orden superó el límite de {timeout} segundos y se detuvo.") from error
    output = (done.stdout + done.stderr).strip()
    warning = CHAINED_WARNING if ";" in str(args["command"]) or "\n" in str(args["command"]).strip() else ""
    return f"Código de salida: {done.returncode}{warning}\n{output[-OUTPUT_LIMIT:]}"


def _shell(command: str) -> list[str]:
    if sys.platform == "win32":   # PowerShell 5 escribe en la página de códigos OEM si no se le dice UTF-8
        utf8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $OutputEncoding = [Text.Encoding]::UTF8; "
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", utf8 + command]
    return ["sh", "-c", command]


TOOLS = (
    Tool("run_command", "Ejecuta una orden en la carpeta del proyecto (PowerShell en Windows).",
         {"command": {"type": "string"}, "timeout_s": {"type": "integer"}}, ("command",),
         Risk.EXTERNAL, run_command, "command"),
)
