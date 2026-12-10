"""Ejecutar órdenes en la carpeta del proyecto, con límite de tiempo."""
from __future__ import annotations

import re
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


BROAD_GIT = ("No se hace «git add -A», «git add .» ni «git commit -a»: añade los archivos uno a uno "
             "(git add -- ruta1 ruta2) o usa git_commit con paths. Con varias cuadrillas trabajando a la vez, un "
             "commit de todo se lleva trabajo ajeno a medias o archivos que no son de la orden.")
SEGMENTS = re.compile(r"[;&|\n]+")
GIT_OPTION_WITH_VALUE = {"-c", "-C", "--git-dir", "--work-tree"}
BROAD_ADD = {"-A", "--all", "-u", "--update", ".", "*", ":/", "./", "--ignore-removal"}


def broad_git(command: str) -> bool:
    """¿Prepara o confirma todo de golpe? `git add -A`, `git add .`, `git commit -a` y sus variantes."""
    for segment in SEGMENTS.split(command):
        words = [word.strip("'\"") for word in segment.split()]
        while words and words[0].lower() not in ("git", "git.exe"):
            words.pop(0)
        if not words:
            continue
        rest = words[1:]
        while rest and rest[0].startswith("-"):           # opciones de git antes de la orden (-c clave=valor)
            rest = rest[2:] if rest[0] in GIT_OPTION_WITH_VALUE else rest[1:]
        if not rest:
            continue
        verb, options = rest[0].lower(), rest[1:]
        if verb == "add" and any(word in BROAD_ADD for word in options):
            return True
        if verb == "commit":
            skip = False
            for word in options:
                if skip:
                    skip = False
                    continue
                if word in ("-m", "--message", "-F", "--file", "-C", "-c"):
                    skip = True
                    continue
                if word == "--all" or (re.fullmatch(r"-[a-zA-Z]+", word) and "a" in word):
                    return True
    return False


def run_command(workspace: Workspace, args: dict[str, Any]) -> str:
    if broad_git(str(args["command"])):
        raise ToolError(BROAD_GIT)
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
