"""Programas externos lanzados desde el servidor: sin ventana de consola y sin heredar la entrada estándar.

La entrada estándar del servidor es la tubería que lo une a AGRO.exe y la lee otro hilo. Un hijo que la
heredara podría bloquearse en Windows o robar el aviso de cierre."""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
from typing import Any

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW


def child_environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Entorno para un programa hijo: el del servidor sin nada de AGRO (ni su token ni sus rutas internas)."""
    clean = {name: value for name, value in os.environ.items() if not name.upper().startswith("AGRO_")}
    return {**clean, **(extra or {})}


def _options(options: dict[str, Any]) -> dict[str, Any]:
    if options.get("env") is None:
        options["env"] = child_environment()
    return options


def run(arguments: list[str], **options: Any) -> subprocess.CompletedProcess:
    """Con `input`, el programa recibe ese texto por su entrada; sin él, una entrada vacía."""
    stdin = {} if "input" in options else {"stdin": subprocess.DEVNULL}
    return subprocess.run(arguments, creationflags=NO_WINDOW, check=False, **stdin, **_options(options))


def start(arguments: list[str], **options: Any) -> subprocess.Popen:
    quiet = subprocess.DEVNULL
    return subprocess.Popen(arguments, stdin=quiet, stdout=quiet, stderr=quiet, creationflags=NO_WINDOW,
                            **_options(options))


def converse(arguments: list[str], **options: Any) -> subprocess.Popen:
    """Programa con el que se habla por su entrada y su salida (servidores MCP por stdio)."""
    return subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=NO_WINDOW, **_options(options))


def run_tree(arguments: list[str], timeout: float, input: str | None = None,  # noqa: A002 - como subprocess
             **options: Any) -> subprocess.CompletedProcess:
    """Como `run`, pero si se pasa de tiempo cae el árbol entero (una orden que lanzó otros programas no deja
    nietos vivos). Salida en UTF-8."""
    group = {} if sys.platform == "win32" else {"start_new_session": True}
    feed = subprocess.PIPE if input is not None else subprocess.DEVNULL
    with subprocess.Popen(arguments, stdin=feed, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=NO_WINDOW, **group, **_options(options)) as process:
        try:
            out, err = process.communicate(input.encode("utf-8") if input is not None else None, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(process)
            process.communicate()
            raise
    decode = lambda data: (data or b"").decode("utf-8", errors="replace")   # noqa: E731
    return subprocess.CompletedProcess(arguments, process.returncode, decode(out), decode(err))


def _kill_tree(process: subprocess.Popen) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, check=False)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.kill()
