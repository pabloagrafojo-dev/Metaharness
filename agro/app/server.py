"""Sirve la interfaz y la API local, solo en 127.0.0.1."""
from __future__ import annotations

import argparse
import hmac
import json
import logging
import mimetypes
import os
import secrets
import sys
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from ..agent import assistant, progress
from ..brain.store import BrainError
from ..connectors.registry import disconnect as disconnect_connectors
from ..engine import client
from ..engine.manager import ENGINE, prepare_principal
from ..flows import runner, schedule
from ..harnesses import crews
from ..policy import audit
from ..policy.modes import Mode
from ..tools import registry
from . import (
    backup,
    brain_api,
    connectors_api,
    crews_api,
    flows_api,
    notices_api,
    processes,
    profile,
    project_api,
    providers_api,
    settings_api,
    voice_api,
    workspace_api,
)
from .config import load_settings

# Windows puede tener mal registrados estos tipos
TYPES = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml"}
MAX_BODY_BYTES = 2_000_000
MAX_MESSAGE_BYTES = 40_000_000     # un mensaje al asistente lleva hasta 4 imágenes de 6 MB en base64
SOCKET_TIMEOUT_S = 60
BACKUP_DELAY_S = 45            # la copia diaria espera a que el cerebro esté preparado
# Token de esta sesión: lo crea AGRO.exe y se lo da a la interfaz en el fragmento de la dirección (#t=…), que
# no viaja en las peticiones. Sin él, ningún otro programa ni otro usuario del equipo puede usar la API.
# Se saca del entorno al leerlo: ningún programa hijo (órdenes, git, cuadrillas, conectores) lo hereda.
FROM_LAUNCHER = "AGRO_TOKEN" in os.environ
API_TOKEN = os.environ.pop("AGRO_TOKEN", "") or secrets.token_urlsafe(32)
audit.never_record(API_TOKEN)
TOKEN_FILE = "sesion.token"        # copia para los guiones del usuario (mismo usuario); se borra al cerrar


def private_file(path: Path) -> None:
    """En Windows, solo el usuario actual puede leer el archivo (sin permisos heredados de la carpeta)."""
    if sys.platform == "win32":
        user = os.environ.get("USERNAME", "")
        if user:
            processes.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"],
                          capture_output=True, timeout=10)


def token_path() -> Path:
    """Fuera de cualquier proyecto: las cuadrillas trabajan en la carpeta del proyecto (que puede ser la de
    AGRO) y no deben encontrar ahí la llave de la API de AGRO."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "state")
    return Path(base) / "AGRO" / TOKEN_FILE
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "media-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
UI_DIR = load_settings().ui_dir
ASSETS = {"index.html", "styles.css", "favicon.ico", "agro.svg",
          *(f"js/{path.name}" for path in (UI_DIR / "js").glob("*.js"))}
DRAIN_BYTES = 1_000_000           # lo que se lee de un cuerpo rechazado antes de cerrar
DRAIN_TIMEOUT_S = 0.5
log = logging.getLogger("agro.server")


class Handler(BaseHTTPRequestHandler):
    timeout = SOCKET_TIMEOUT_S      # un cliente que no termina de enviar no retiene un hilo para siempre

    def log_message(self, format: str, *args: object) -> None:
        """Al registro de la aplicación: sin consola no existe la salida de errores que usa la clase base."""
        log.debug("%s %s", self.address_string(), format % args)

    def send_data(self, status: int, data: bytes, kind: str = "application/json; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status: int, payload: dict) -> None:
        self.send_data(status, json.dumps(payload).encode())

    def allowed(self) -> bool:
        """Solo peticiones hechas desde la propia interfaz local; la API, además, con el token de la sesión."""
        host = self.headers.get("Host")
        port = self.server.server_port
        local = host in (f"127.0.0.1:{port}", f"localhost:{port}")
        if not local or self.headers.get("Origin") not in (None, "http://" + host):
            return False
        if not urlsplit(self.path).path.startswith("/api/"):
            return True
        return hmac.compare_digest(self.headers.get("X-AGRO-Token", ""), API_TOKEN)

    def refuse(self, status: int, message: str) -> None:
        self.send_json(status, {"error": message})

    def reject(self, status: int, message: str) -> None:
        """Rechaza un POST antes de leer su cuerpo: lo drena (acotado) y cierra la conexión.

        En Windows, cerrar un socket con bytes sin leer envía un RST y el cliente pierde la respuesta.
        """
        self.close_connection = True
        try:
            pending, wait = max(0, min(int(self.headers.get("Content-Length", "0") or 0), DRAIN_BYTES)), DRAIN_TIMEOUT_S
        except ValueError:
            pending, wait = 65_536, 0.1     # longitud ilegible: se recoge lo que ya haya llegado
        if pending:
            previous = self.connection.gettimeout()
            try:
                self.connection.settimeout(wait)
                while pending > 0 and (chunk := self.rfile.read1(min(pending, 65_536))):
                    pending -= len(chunk)
            except OSError:
                pass
            finally:
                self.connection.settimeout(previous)
        self.send_json(status, {"error": message})

    def do_GET(self) -> None:
        if not self.allowed():
            return self.refuse(403, "Petición no autorizada.")
        url = urlsplit(self.path)
        name = url.path.removeprefix("/") or "index.html"
        if name in GET_ROUTES:
            return self.answer(GET_ROUTES[name], dict(parse_qsl(url.query)))
        if name == "hola":       # AGRO.exe comprueba que quien contesta en el puerto es el proceso que arrancó
            return self.send_json(200, {"app": "AGRO", "pid": os.getpid()})
        if name == "api/model":
            return self.send_model()
        if name == "api/engine/status":
            return self.send_json(200, ENGINE.status().as_dict())
        if name == "api/agent/tools":
            return self.send_json(200, {"tools": [{"name": tool.name, "description": tool.description,
                                                   "risk": tool.risk.value} for tool in registry.TOOLS.values()]})
        if name == "api/agent/audit":
            return self.send_json(200, {"entries": audit.recent()})
        if name not in ASSETS:
            return self.refuse(404, "No existe.")
        kind = TYPES.get(Path(name).suffix) or mimetypes.guess_type(name)[0] or "text/plain"
        self.send_data(200, (UI_DIR / name).read_bytes(), kind)

    def send_model(self) -> None:
        try:
            self.send_json(200, {"model": client.active_model()})
        except client.EngineError as error:
            self.send_json(503, {"error": str(error)})

    def do_POST(self) -> None:
        if not self.allowed():
            return self.reject(403, "Petición no autorizada.")
        path = urlsplit(self.path).path
        route = POST_ROUTES.get(path)
        if route is None:
            return self.reject(404, "Ruta desconocida.")
        if self.headers.get_content_type() != "application/json":
            return self.reject(415, "El cuerpo tiene que ser JSON.")
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            return self.reject(400, "Content-Length no válido.")
        limit = MAX_MESSAGE_BYTES if path == "/api/agent/message" else MAX_BODY_BYTES
        if length <= 0:
            return self.reject(400, "Falta el cuerpo JSON.")
        if length > limit:
            return self.reject(413, f"El cuerpo supera el máximo de {limit // 1_000_000} MB.")
        try:
            payload = json.loads(self.rfile.read(length))
        except ValueError:
            return self.send_json(400, {"error": "Petición inválida."})
        if not isinstance(payload, dict):
            return self.send_json(400, {"error": "Petición inválida."})
        self.answer(route, payload, "" if path in NOT_AUDITED else path)

    def answer(self, route: Callable[[dict], dict], payload: dict, admin: str = "") -> None:
        try:
            status, body, outcome = 200, route(payload), "hecho"
        except BrainError as error:
            status, body, outcome = 404, {"error": str(error)}, f"error: {error}"
        except ValueError as error:
            status, body, outcome = 400, {"error": str(error)}, f"error: {error}"
        except client.EngineError as error:
            status, body, outcome = 503, {"error": str(error)}, f"error: {error}"
        except Exception:
            log.exception("Fallo inesperado en %s", self.path)
            status, outcome = 500, "fallo interno"
            body = {"error": "Fallo interno del servidor. Detalle en data/servidor.log."}
        if admin:      # antes de responder: quien recibe la respuesta ya lo encuentra apuntado
            _audit_admin(admin, payload, outcome)
        self.send_json(status, body)


# Cambios de seguridad o de configuración que hace el usuario desde la interfaz: quedan en el registro de auditoría
# como las funciones de AGRO (quién, qué, sobre qué y cómo acabó). Nunca se guardan claves: solo los nombres.
# Toda petición que cambia algo queda en la auditoría, salvo las de la propia conversación (el asistente
# registra cada función que ejecuta) y las de solo presentación. Lista de exclusión: una ruta nueva se audita.
NOT_AUDITED = {"/api/agent/message", "/api/agent/stop", "/api/voice/speech", "/api/client-error"}
ADMIN_TARGET_KEYS = ("name", "nombre", "provider", "principal", "root", "model", "repo", "file", "server", "command",
                     "base_url", "id", "brain", "flow", "path", "mode", "run", "decision", "approved")


def _audit_admin(path: str, payload: dict, outcome: str) -> None:
    target = " · ".join(f"{key}={str(payload[key])[:120]}" for key in ADMIN_TARGET_KEYS
                        if payload.get(key) not in (None, "", [], {}))
    allowed = payload.get("allowed", payload.get("authorized"))
    if isinstance(allowed, bool):
        target += f" · {'autoriza' if allowed else 'retira'}"
    try:
        audit.record(audit.AuditEntry("usuario", path.removeprefix("/api/"), target or "-", "explicit", "libre",
                                      "clic", outcome[:300]))
    except Exception:       # el registro nunca impide responder
        log.exception("No se pudo apuntar %s en la auditoría", path)


class LocalServer(ThreadingHTTPServer):
    """Sin reutilizar la dirección: en Windows permitiría arrancar dos servidores en el mismo puerto."""

    allow_reuse_address = False
    daemon_threads = True


def agent_message(payload: dict) -> dict:
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Falta el mensaje.")
    mode = Mode(payload.get("mode", Mode.ASK.value))
    prepare_principal()
    pictures = payload.get("images") or []
    if not isinstance(pictures, list):
        raise ValueError("Las imágenes van en una lista.")
    return assistant.send(text.strip(), mode, payload.get("session"), pictures)


def agent_approval(payload: dict) -> dict:
    session = payload.get("session")
    if not isinstance(session, str) or not isinstance(payload.get("approved"), bool):
        raise ValueError("Falta la conversación o la decisión.")
    prepare_principal()
    return assistant.resolve(session, payload["approved"], payload.get("forSession") is True)


def client_error(payload: dict) -> dict:
    """Los fallos de la interfaz quedan en el registro del servidor: sin consola, es el único sitio donde verlos."""
    log.warning("Interfaz: %s", str(payload.get("message", ""))[:2000])
    return {}


def agent_stop(payload: dict) -> dict:
    session = payload.get("session")
    if not isinstance(session, str):
        raise ValueError("Falta la conversación.")
    assistant.stop(session)
    return {"stopping": True}


def engine_start(payload: dict) -> dict:
    return ENGINE.start().as_dict()


def engine_stop(payload: dict) -> dict:
    ENGINE.stop()
    return ENGINE.status().as_dict()


POST_ROUTES = {"/api/agent/message": agent_message, "/api/agent/stop": agent_stop,
               "/api/agent/approval": agent_approval,
               "/api/engine/start": engine_start, "/api/engine/stop": engine_stop, "/api/client-error": client_error,
               **brain_api.POST_ROUTES, **workspace_api.POST_ROUTES, **project_api.POST_ROUTES,
               **flows_api.POST_ROUTES, **settings_api.POST_ROUTES, **providers_api.POST_ROUTES,
               **crews_api.POST_ROUTES, **connectors_api.POST_ROUTES, **voice_api.POST_ROUTES, **profile.POST_ROUTES}
GET_ROUTES = {"api/agent/progress": lambda query: progress.read(query.get("session", "")),
              **brain_api.GET_ROUTES, **workspace_api.GET_ROUTES, **project_api.GET_ROUTES,
              **flows_api.GET_ROUTES, **settings_api.GET_ROUTES, **providers_api.GET_ROUTES,
              **crews_api.GET_ROUTES, **notices_api.GET_ROUTES, **connectors_api.GET_ROUTES, **profile.GET_ROUTES}


def stop_when_parent_exits(server: LocalServer) -> None:
    """La aplicación de escritorio mantiene abierta la entrada estándar. Si se cierra, aunque sea de golpe,
    la lectura termina y el servidor se apaga: no quedan procesos huérfanos."""
    sys.stdin.buffer.read()
    log.info("La aplicación se ha cerrado: apagando el servidor")
    server.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor local de AGRO")
    parser.add_argument("--parent-pipe", action="store_true", help="apagarse cuando se cierre la entrada estándar")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    with LocalServer((settings.host, settings.port), Handler) as server:
        # Todo lo de fondo, solo con el puerto ya enlazado: si otro AGRO lo tiene, este no toca nada (ni marca
        # como interrumpidas las máquinas que el otro tiene en marcha)
        if interrupted := runner.recover():
            log.info("%s ejecuciones de máquinas quedaron interrumpidas; se pueden reanudar", interrupted)
        threading.Thread(target=brain_api.prepare, name="cerebro", daemon=True).start()
        threading.Thread(target=backup.daily, args=(BACKUP_DELAY_S,), name="copia-diaria", daemon=True).start()
        token_file = token_path()
        (settings.data_dir / TOKEN_FILE).unlink(missing_ok=True)     # la copia antigua, dentro del proyecto
        crews.forget_leftovers()
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(API_TOKEN, encoding="utf-8")
        private_file(token_file)
        log.info("AGRO en http://%s:%s", settings.host, server.server_port)
        if not FROM_LAUNCHER:    # arrancado a mano: la dirección solo a la consola, nunca al registro
            print(f"Abre http://{settings.host}:{server.server_port}/#t={API_TOKEN}", file=sys.stderr, flush=True)
        if options.parent_pipe:
            threading.Thread(target=stop_when_parent_exits, args=(server,), daemon=True).start()
        clock = threading.Event()
        threading.Thread(target=schedule.run_forever, args=(clock,), name="programadas", daemon=True).start()
        try:
            server.serve_forever()
        finally:
            clock.set()
            disconnect_connectors()
            ENGINE.stop()
            token_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
