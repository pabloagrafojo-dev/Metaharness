"""Funciones para repasar el equipo, encargar trabajo a otras cuadrillas (arneses) y autorizarlas."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from ..harnesses import background, crews
from ..policy.modes import ACTIVE_MODE, Risk
from ..workspace.project import Workspace, pinned
from .base import Tool, ToolError

DEFAULT_TIMEOUT_S = 900
MAX_TIMEOUT_S = 3600
COST_NAMES = {"local": "local, gratis", "gratis": "gratis", "suscripcion": "suscripción",
              "cupo-pequeno": "cupo pequeño: lo justo"}


def in_parallel(workspace: Workspace, label: str, work: Callable[[], str], scope: tuple[str, ...] = (),
                builds: bool = False) -> str:
    """Lanza el trabajo en segundo plano y vuelve enseguida; su resultado entra solo en la conversación."""
    from ..agent import sessions

    session = sessions.ACTIVE_SESSION.get()
    if session is None:         # sin conversación (una máquina, una prueba): se hace en serie
        return work()

    def pinned_work() -> str:   # mismo proyecto aunque el usuario cambie de pestaña mientras tanto
        with pinned(workspace):
            return work()
    try:
        job = background.start(session.id, label, pinned_work, scope, builds)
    except background.BackgroundError as error:
        raise ToolError(str(error)) from error
    return (f"En marcha en paralelo: {label} (encargo {job.id}). Sigue con otra cosa que no dependa de esto: su "
            "resultado te llegará solo a la conversación cuando acabe. «encargos» para ver o esperar.")


def delegate(workspace: Workspace, args: dict[str, Any]) -> str:
    timeout = min(int(args.get("limite_s", DEFAULT_TIMEOUT_S)), MAX_TIMEOUT_S)
    mode = ACTIVE_MODE.get()

    def work() -> str:
        try:
            who, report = crews.delegate_best(str(args["encargo"]), mode, workspace.root, timeout,
                                              specialty=str(args.get("especialidad", "")),
                                              demanding=bool(args.get("exigente", False)),
                                              preferred=str(args.get("cuadrilla", "")))
        except crews.CrewError as error:
            raise ToolError(str(error)) from error
        return report if report.startswith(who) else f"Lo hizo {who}.\n{report}"
    if args.get("en_paralelo"):
        first = next((line.strip() for line in str(args["encargo"]).splitlines() if line.strip()), "encargo")
        who = str(args.get("cuadrilla") or args.get("especialidad") or "la mejor cuadrilla")
        return in_parallel(workspace, f"{who}: {first[:80]}", work)
    return work()


def jobs(workspace: Workspace, args: dict[str, Any]) -> str:
    """Los encargos en paralelo de esta conversación: cuáles siguen y lo que ya ha vuelto."""
    from ..agent import sessions

    session = sessions.ACTIVE_SESSION.get()
    if session is None:
        return "No hay conversación: no hay encargos en paralelo."
    if str(args.get("accion", "ver")) == "esperar":
        limit = max(10, min(int(args.get("limite_s", 600)), MAX_TIMEOUT_S))
        background.wait(session.id, limit)
    back = background.collect(session.id)
    live = background.running(session.id)
    lines = [background.report(job) for job in back]
    lines.append("En marcha: " + ("; ".join(background.describe(job) for job in live) if live else "ninguno."))
    return "\n\n".join(lines)


def review_team(workspace: Workspace, args: dict[str, Any]) -> str:
    """Quién hay hoy en el equipo, para qué vale y si se le puede encargar algo ahora."""
    lines = []
    for report in crews.overview():
        if not report["installed"]:
            state = "no instalada"
        elif not report["compatible"]:
            state = f"versión sin las opciones que se usan ({', '.join(report['missing'])})"
        elif not report["authorized"]:
            state = "instalada, sin autorizar por el usuario"
        elif report["restingUntil"]:
            state = f"sin crédito hasta las {time.strftime('%H:%M', time.localtime(report['restingUntil']))}"
        else:
            state = "lista"
        figures = (f"{report['tasks']} ejecuciones; {report['good']} órdenes verificadas; "
                   f"{report['failed']} fallos de ejecución" if report["tasks"]
                   else "sin encargos aún")
        lines.append(f"- {report['name']} ({state}). {', '.join(report['specialties'])}; nivel {report['level']}/5; "
                     f"{COST_NAMES.get(report['cost'], report['cost'])}; {figures}. Nodo: {report['page']}")
    lines.append("- AGRO (local): arquitecto de software, desarrollador full stack y responsable del equipo, "
                 "bajo la dirección del usuario.")
    return "Equipo disponible:\n" + "\n".join(lines)


def authorize(workspace: Workspace, args: dict[str, Any]) -> str:
    """Siempre pide permiso explícito: es el usuario quien autoriza, con un clic en la tarjeta."""
    name = str(args["cuadrilla"])
    try:
        crews.set_authorized(name, True)
    except crews.CrewError as error:
        raise ToolError(str(error)) from error
    return f"{name} queda autorizada para recibir encargos."


TOOLS = (
    Tool("revisar_equipo", "Lista las cuadrillas del PC: especialidades, nivel, coste, si están autorizadas o sin "
         "crédito, y cómo les ha ido. Úsala al empezar cada proyecto o plan, antes de repartir trabajo.",
         {}, (), Risk.READ, review_team),
    Tool("delegar", "Encarga un trabajo a otra cuadrilla en la carpeta del proyecto y devuelve su informe. Di la "
         "cuadrilla o solo la especialidad (AGRO elige la mejor disponible; «exigente» para planificar o lo "
         "difícil). Si una se queda sin crédito, pasa sola a la siguiente; si no queda ninguna, te toca a ti en "
         "local. Escribe el encargo completo: objetivo, archivos, criterio de aceptación. Revisa después lo hecho. "
         "«en_paralelo»: vuelve enseguida y la cuadrilla trabaja mientras tú sigues; su informe te llega solo.",
         {"cuadrilla": {"type": "string", "enum": list(crews.CREWS)},
          "especialidad": {"type": "string", "enum": list(crews.SPECIALTIES)},
          "exigente": {"type": "boolean"}, "encargo": {"type": "string"}, "limite_s": {"type": "integer"},
          "en_paralelo": {"type": "boolean"}},
         ("encargo",), Risk.EXTERNAL, delegate, "cuadrilla"),
    Tool("encargos", "Encargos en paralelo de esta conversación. «ver»: cuáles siguen en marcha y los resultados "
         "que ya han vuelto. «esperar»: espera a que acabe alguno (limite_s) y trae su resultado; úsala solo cuando "
         "no quede nada útil que hacer mientras tanto.",
         {"accion": {"type": "string", "enum": ["ver", "esperar"]}, "limite_s": {"type": "integer"}}, (),
         Risk.READ, jobs),
    Tool("autorizar_cuadrilla", "Pide al usuario que autorice una cuadrilla para recibir encargos. Úsala solo si "
         "El usuario te lo ha pedido.", {"cuadrilla": {"type": "string", "enum": list(crews.CREWS)}}, ("cuadrilla",),
         Risk.EXPLICIT, authorize, "cuadrilla"),
)
