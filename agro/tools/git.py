"""Consultar el estado del repositorio del proyecto."""
from __future__ import annotations

import subprocess
from typing import Any

from ..app import processes
from ..policy.modes import Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError

TIMEOUT_S = 20
OUTPUT_LIMIT = 12_000
MAX_COMMITS = 50
# Un repositorio ajeno puede traer en .git/config programas que git lanzaría al mirar el estado o un diff
# (fsmonitor, diff externo, textconv, paginador...). Se anulan en cada llamada. Los ganchos de commit
# se respetan: .git/hooks no viaja al clonar, son del dueño del equipo.
SAFE_CONFIG = ("-c", "core.quotepath=false", "-c", "core.fsmonitor=false", "-c", "core.pager=cat",
               "-c", "diff.external=", "-c", "core.sshCommand=", "-c", "credential.helper=")
SAFE_ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_EXTERNAL_DIFF": "", "GIT_PAGER": "cat", "GIT_CONFIG_NOSYSTEM": "1"}
SECRET_PATHSPECS = tuple(f":(exclude,icase,glob){pattern}" for pattern in (
    "**/.env", "**/.env.*", "**/*.pem", "**/*.key", "**/*.p12", "**/*.pfx", "**/id_rsa*", "**/id_ed25519*"))


def git_status(workspace: Workspace, args: dict[str, Any]) -> str:
    return _git(workspace, "status", "--short", "--branch") or "Sin cambios."


def git_diff(workspace: Workspace, args: dict[str, Any]) -> str:
    options = ["--no-ext-diff", "--no-textconv", *(["--staged"] if args.get("staged") else [])]
    paths = ["--", workspace.relative(workspace.resolve(str(args["path"])))] if args.get("path") else ["--", ".",
                                                                                                         *SECRET_PATHSPECS]
    return _git(workspace, "diff", *options, *paths) or "Sin diferencias."


def git_log(workspace: Workspace, args: dict[str, Any]) -> str:
    count = max(1, min(int(args.get("count", 10)), MAX_COMMITS))
    return _git(workspace, "log", f"-{count}", "--oneline")


def git_commit(workspace: Workspace, args: dict[str, Any]) -> str:
    """Prepara solo los archivos indicados y confirma con el mensaje dado. Nunca «todo»: con varias cuadrillas
    trabajando a la vez, un commit de todo se llevaría trabajo ajeno a medias."""
    message = str(args.get("message", "")).strip()
    if not message:
        raise ToolError("El commit necesita un mensaje que diga qué cambia y por qué.")
    paths = [workspace.relative(workspace.resolve(str(path))) for path in args.get("paths") or []]
    if not paths:
        raise ToolError("Di qué archivos entran en el commit (paths): nunca se confirma todo de golpe.")
    _git(workspace, "add", "--", *paths, *SECRET_PATHSPECS)       # un secreto dentro de una carpeta no entra
    ready = _git(workspace, "diff", "--cached", "--name-only", "--no-renames", "--", *paths,
                 *SECRET_PATHSPECS).splitlines()
    if not ready:
        raise ToolError("No hay cambios que confirmar en esos archivos.")
    _git(workspace, "commit", "-m", message, "--only", "--", *ready)
    return _git(workspace, "log", "-1", "--stat", "--format=%h %s")


def commit_everything(workspace: Workspace, message: str) -> str:
    """El botón «Confirmar» de la vista Repositorio: lo pide el usuario, que sí confirma todo lo cambiado (menos
    secretos). AGRO y las cuadrillas no tienen este camino: su git_commit exige rutas."""
    message = message.strip()
    if not message:
        raise ToolError("El commit necesita un mensaje que diga qué cambia y por qué.")
    _git(workspace, "add", "-A", "--", ".", *SECRET_PATHSPECS)
    _git(workspace, "commit", "-m", message)
    return _git(workspace, "log", "-1", "--stat", "--format=%h %s")


def git_branches(workspace: Workspace, args: dict[str, Any]) -> str:
    return _git(workspace, "branch", "--format=%(HEAD) %(refname:short)")


def _git(workspace: Workspace, *arguments: str) -> str:
    try:
        done = processes.run(["git", *SAFE_CONFIG, *arguments], cwd=workspace.root,
                             env=processes.child_environment(SAFE_ENV),
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ToolError(f"No se pudo ejecutar git: {error}") from error
    if done.returncode != 0:
        raise ToolError(done.stderr.strip() or "git devolvió un error.")
    return done.stdout.strip()[:OUTPUT_LIMIT]


TOOLS = (
    Tool("git_status", "Rama actual y archivos cambiados.", {}, (), Risk.READ, git_status),
    Tool("git_diff", "Diferencias sin confirmar. Con staged, las ya preparadas.",
         {"path": {"type": "string"}, "staged": {"type": "boolean"}}, (), Risk.READ, git_diff, "path"),
    Tool("git_log", "Últimos commits.", {"count": {"type": "integer"}}, (), Risk.READ, git_log),
    Tool("git_branches", "Ramas locales; la actual va marcada con *.", {}, (), Risk.READ, git_branches),
    Tool("git_commit", "Confirma en el repositorio del proyecto solo los archivos de paths (obligatorio: nunca "
         "todo de golpe). Revisa antes el diff y escribe un mensaje que diga qué cambia y por qué.",
         {"message": {"type": "string"}, "paths": {"type": "array", "items": {"type": "string"}}},
         ("message", "paths"), Risk.WRITE, git_commit, "message"),
)
