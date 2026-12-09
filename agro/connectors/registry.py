"""Conectores que el usuario ha añadido: su configuración, su estado y sus herramientas para AGRO.

La configuración vive en `data/conectores.json` sin secretos: el valor de cada variable de entorno se guarda
en el Administrador de credenciales. Cada conector arranca la primera vez que hace falta y sus herramientas
entran en el catálogo de AGRO como `<conector>__<herramienta>`, siempre con riesgo «externo»."""
from __future__ import annotations

import json
import logging
import re
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..app import atomic
from ..app.config import load_settings
from ..engine import credentials
from ..policy.modes import Risk
from ..tools.base import Tool, ToolError
from ..workspace.project import Workspace
from .mcp_client import McpError, McpServer

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
SEPARATOR = "__"
log = logging.getLogger(__name__)
_lock = threading.Lock()
_config_lock = threading.RLock()      # leer-cambiar-escribir conectores.json, de uno en uno
CMD_META = re.compile(r'[&|<>^%!"\r\n]')
DESCRIPTION_LIMIT = 1_000


@dataclass
class Connection:
    name: str
    server: McpServer
    tools: list[Tool] = field(default_factory=list)
    error: str = ""


_connections: dict[str, Connection] = {}


def configured() -> list[dict[str, Any]]:
    path = _path()
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def save(entry: dict[str, Any]) -> dict[str, Any]:
    name = str(entry.get("name", "")).strip().lower()
    if not NAME.match(name):
        raise ValueError("El nombre va en minúsculas, con letras, números o guiones (máximo 31).")
    command = str(entry.get("command", "")).strip()
    if not command:
        raise ValueError("Falta el programa que arranca el conector.")
    args = [str(arg) for arg in entry.get("args", [])]
    program = shutil.which(command) or command
    if Path(program).suffix.lower() in (".cmd", ".bat") and any(CMD_META.search(arg) for arg in args):
        raise ValueError(f"{command} es un guion de cmd: sus argumentos no pueden llevar & | < > ^ % ! ni comillas "
                         "(cmd.exe los tomaría como órdenes).")
    secrets = {str(key).strip(): str(value) for key, value in (entry.get("env") or {}).items() if str(key).strip()}
    for key in secrets:
        _check_env_name(key)
    for key, value in secrets.items():
        if value.strip():   # vacío: se conserva el valor ya guardado
            try:
                credentials.write(credentials.CONNECTOR, name, key, secret=value)
            except credentials.CredentialError as error:
                raise ValueError(str(error)) from error
    with _config_lock:
        previous = next((item for item in configured() if item["name"] == name), None)
        env_names = sorted(set(previous["env"] if previous else []) | set(secrets))
        clean = {"name": name, "command": command, "args": args, "env": env_names,
                 "enabled": entry.get("enabled", True) is not False}
        _write([item for item in configured() if item["name"] != name] + [clean])
    disconnect(name)
    return clean


def remove(name: str) -> None:
    entry = next((item for item in configured() if item["name"] == name), None)
    if entry is None:
        raise ValueError(f"No existe el conector {name}.")
    disconnect(name)
    for key in entry["env"]:
        credentials.delete(credentials.CONNECTOR, name, key, legacy=_legacy_secret(name, key))
    with _config_lock:
        _write([item for item in configured() if item["name"] != name])


def tools() -> list[Tool]:
    """Herramientas de todos los conectores activos. Arranca los que aún no están en marcha."""
    found: list[Tool] = []
    for entry in configured():
        if entry["enabled"]:
            found += _connect(entry).tools
    return found


def overview() -> list[dict[str, Any]]:
    result = []
    for entry in configured():
        connection = _connections.get(entry["name"])
        state = "apagado" if connection is None else "error" if connection.error else "conectado"
        result.append({**entry, "state": state, "error": connection.error if connection else "",
                       "tools": [{"name": tool.name, "description": tool.description}
                                 for tool in (connection.tools if connection else [])]})
    return result


def disconnect(name: str | None = None) -> None:
    with _lock:
        for key in [name] if name else list(_connections):
            connection = _connections.pop(key, None)
            if connection:
                connection.server.stop()


def _connect(entry: dict[str, Any]) -> Connection:
    with _lock:
        connection = _connections.get(entry["name"])
        if connection and (connection.error or connection.server.running):
            return connection
        env = {key: credentials.read(credentials.CONNECTOR, entry["name"], key,
                                     legacy=_legacy_secret(entry["name"], key)) or "" for key in entry["env"]}
        connection = Connection(entry["name"], McpServer(entry["command"], entry["args"], env))
        _connections[entry["name"]] = connection
        try:
            connection.server.start()
            connection.tools = [_as_tool(entry["name"], connection.server, spec) for spec in connection.server.tools()]
        except McpError as error:
            connection.error = str(error)
            connection.server.stop()
            log.warning("Conector %s sin conectar: %s", entry["name"], error)
        return connection


def _as_tool(connector: str, server: McpServer, spec: dict[str, Any]) -> Tool:
    schema = spec.get("inputSchema") or {}
    remote = str(spec["name"])

    def run(workspace: Workspace, args: dict[str, Any]) -> str:
        try:
            return server.call(remote, args)
        except McpError as error:
            raise ToolError(f"El conector {connector} falló: {error}") from error
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", f"{connector}{SEPARATOR}{remote}")[:64]
    description = f"[Conector {connector}] {str(spec.get('description', ''))[:DESCRIPTION_LIMIT]}".strip()
    return Tool(name, description, schema.get("properties", {}), tuple(schema.get("required", [])), Risk.EXTERNAL, run)


def _legacy_secret(connector: str, variable: str) -> str:
    return f"conector-{connector}-{variable}"


ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
# Variables que cambiarían qué programa se ejecuta o cómo: un conector no puede fijarlas.
RESERVED_ENV = {"PATH", "PATHEXT", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME", "PYTHONUSERBASE", "COMSPEC",
                "NODE_OPTIONS", "NODE_PATH", "SYSTEMROOT", "WINDIR", "LD_PRELOAD", "LD_LIBRARY_PATH",
                "DYLD_INSERT_LIBRARIES", "PERL5OPT", "RUBYOPT", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS",
                "DOTNET_STARTUP_HOOKS", "ELECTRON_RUN_AS_NODE", "NODE_EXTRA_CA_CERTS", "NODE_TLS_REJECT_UNAUTHORIZED",
                "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "HTTP_PROXY", "HTTPS_PROXY",
                "ALL_PROXY", "NO_PROXY", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"}
RESERVED_PREFIXES = ("AGRO", "GIT_", "NPM_CONFIG_", "COR_", "CORECLR_", "UV_")


def _check_env_name(variable: str) -> None:
    upper = variable.upper()
    if not ENV_NAME.fullmatch(variable) or upper in RESERVED_ENV or upper.startswith(RESERVED_PREFIXES):
        raise ValueError(f"Nombre de variable no válido para un conector: {variable!r}")


def _path() -> Path:
    return load_settings().data_dir / "conectores.json"


def _write(items: list[dict[str, Any]]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, items)
