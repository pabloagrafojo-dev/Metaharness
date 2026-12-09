"""Cliente MCP por stdio: arranca el servidor, saluda, lista sus herramientas y las llama.

El transporte stdio de MCP es JSON-RPC 2.0, un mensaje por línea. Un hilo lee la salida del servidor y
reparte cada respuesta a quien la espera; si el servidor se cuelga, la llamada vence por tiempo."""
from __future__ import annotations

import contextlib
import json
import os
import queue
import shutil
import subprocess
import threading
from itertools import count
from typing import Any

from ..app import processes

PROTOCOL = "2025-06-18"
START_TIMEOUT_S = 30
CALL_TIMEOUT_S = 120
MAX_LINE = 4_000_000        # un mensaje JSON-RPC más grande se descarta (no se acumula en memoria)
OUTPUT_LIMIT = 24_000      # lo que vuelve de una herramienta al modelo
MAX_TOOL_PAGES = 50


class McpError(RuntimeError):
    """El servidor MCP no arrancó, no respondió a tiempo o devolvió un error."""


class McpServer:
    def __init__(self, command: str, args: list[str], env: dict[str, str] | None = None) -> None:
        self.command, self.args, self.env = command, args, env or {}
        self.process: subprocess.Popen | None = None
        self._ids = count(1)
        self._waiting: dict[int, queue.Queue] = {}
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self) -> dict[str, Any]:
        executable = shutil.which(self.command) or self.command
        try:
            self.process = processes.converse([executable, *self.args], env={**_system_environment(), **self.env})
        except OSError as error:
            raise McpError(f"No se pudo arrancar {self.command}: {error}") from error
        threading.Thread(target=self._read, name=f"mcp-{self.command}", daemon=True).start()
        hello = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                            "clientInfo": {"name": "AGRO", "version": "1"}}, START_TIMEOUT_S)
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return hello

    def tools(self) -> list[dict[str, Any]]:
        found, cursor, seen = [], None, set()
        for _ in range(MAX_TOOL_PAGES):        # un servidor que repite el cursor no deja a AGRO dando vueltas
            page = self.request("tools/list", {"cursor": cursor} if cursor else {})
            found += [tool for tool in page.get("tools", []) if isinstance(tool, dict) and tool.get("name")]
            cursor = page.get("nextCursor")
            if not cursor or cursor in seen:
                return found
            seen.add(cursor)
        return found

    def call(self, tool: str, arguments: dict[str, Any]) -> str:
        result = self.request("tools/call", {"name": tool, "arguments": arguments}, CALL_TIMEOUT_S)
        text = "\n".join(item.get("text", "") if item.get("type") == "text" else f"[{item.get('type')}]"
                         for item in result.get("content", []))
        if result.get("isError"):
            raise McpError((text or "El conector devolvió un error.")[:OUTPUT_LIMIT])
        text = text or json.dumps(result.get("structuredContent", {}), ensure_ascii=False)
        cut = f"\n[…respuesta recortada a {OUTPUT_LIMIT} caracteres]" if len(text) > OUTPUT_LIMIT else ""
        return text[:OUTPUT_LIMIT] + cut

    def request(self, method: str, params: dict[str, Any], timeout: float = CALL_TIMEOUT_S) -> dict[str, Any]:
        if not self.running:
            raise McpError("El conector no está en marcha.")
        message_id = next(self._ids)
        answer: queue.Queue = queue.Queue(maxsize=1)
        with self._lock:
            self._waiting[message_id] = answer
        self._send({"jsonrpc": "2.0", "id": message_id, "method": method, "params": params})
        try:
            reply = answer.get(timeout=timeout)
        except queue.Empty as error:
            raise McpError(f"El conector no respondió a {method} en {timeout:.0f} s.") from error
        finally:
            with self._lock:
                self._waiting.pop(message_id, None)
        if "error" in reply:
            raise McpError(str(reply["error"].get("message", reply["error"])))
        return reply.get("result", {})

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None

    def _send(self, message: dict[str, Any]) -> None:
        process = self.process
        if process is None or process.stdin is None:
            raise McpError("El conector no está en marcha.")
        data = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            with self._write_lock:         # dos hilos escribiendo a la vez mezclarían los mensajes
                process.stdin.write(data)
                process.stdin.flush()
        except (OSError, ValueError) as error:
            raise McpError(f"El conector se cerró: {error}") from error

    def _read(self) -> None:
        try:
            self._read_messages()
        finally:          # el conector terminó: quien esperaba respuesta se entera ya, no a los 120 s
            with self._lock:
                waiting = list(self._waiting.values())
            for waiter in waiting:
                with contextlib.suppress(queue.Full):
                    waiter.put_nowait({"error": {"message": "El conector se cerró."}})

    def _read_messages(self) -> None:
        stream = self.process.stdout if self.process else None
        while stream is not None:
            raw = stream.readline(MAX_LINE + 1)
            if not raw:
                return
            if len(raw) > MAX_LINE and not raw.endswith(b"\n"):   # línea gigante: se descarta entera
                while (rest := stream.readline(MAX_LINE)) and not rest.endswith(b"\n"):
                    pass
                continue
            try:
                message = json.loads(raw)
            except ValueError:
                continue    # algunos servidores escriben avisos sueltos; no son mensajes
            if not isinstance(message, dict):
                continue
            if "method" in message and "id" in message:   # el servidor pide algo (raíces, muestreo): no lo damos
                with contextlib.suppress(McpError):
                    self._send({"jsonrpc": "2.0", "id": message["id"],
                                "error": {"code": -32601, "message": "AGRO no ofrece esa función."}})
                continue
            with self._lock:
                waiter = self._waiting.pop(message.get("id"), None)   # una respuesta repetida ya no bloquea
            if waiter is not None:
                with contextlib.suppress(queue.Full):
                    waiter.put_nowait(message)


# Lo que un programa necesita para arrancar en Windows. Las demás variables de AGRO (y sus secretos) no pasan.
INHERITED_ENV = {"PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE",
                 "HOMEDRIVE", "HOMEPATH", "HOME", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES",
                 "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)",
                 "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "USERNAME", "USERDOMAIN", "COMPUTERNAME",
                 "LANG", "LC_ALL", "PYTHONUTF8", "PYTHONIOENCODING"}


def _system_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if key.upper() in INHERITED_ENV}
