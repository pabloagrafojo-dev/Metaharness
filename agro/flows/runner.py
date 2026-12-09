"""Ejecución de máquinas: paso a paso en orden de dependencias, con traza y pausas para el usuario.

Cada ejecución se guarda en data/ejecuciones/<id>.json después de cada paso, así que se puede consultar y
reanudar. Los pasos de agente los hace AGRO con sus funciones y el modo de permisos elegido al empezar; si una
función pide permiso o el bloque es una revisión humana, la ejecución espera la decisión del usuario."""
from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Callable
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..agent import assistant
from ..app.config import load_settings
from ..brain.pages import new_page
from ..brain.search import search
from ..brain.service import brain_index, project_of, scope
from ..engine import providers
from ..engine.client import EngineError
from ..engine.manager import prepare_principal
from ..harnesses import crews
from ..policy.modes import Mode, Risk, Verdict, verdict
from ..workspace.project import Workspace, current_workspace, pinned
from . import store

log = logging.getLogger("agro.flows")
RUN_ID = re.compile(r"[0-9a-f]{12}")

PASS = {"start", "end", "note", "input", "output", "merge", "parallel"}
AGENT = {"agent", "prompt", "code", "tool", "skill"}
DECIDERS = {"condition", "router"}     # eligen por qué salida sigue la máquina
SUPPORTED = PASS | AGENT | DECIDERS | {"memory", "memory_write", "review", "wait", "subflow"}
MAX_DEPTH = 3       # submáquinas dentro de submáquinas, como mucho
FINISHED = ("terminada", "fallida", "detenida")
OUTPUT_LIMIT = 4000
_lock = threading.Lock()


class RunError(ValueError):
    """La ejecución no puede empezar o no admite esa decisión."""


def unsupported(flow: dict[str, Any]) -> list[str]:
    return sorted({step["kind"] for step in flow["steps"] if step["kind"] not in SUPPORTED})


def start(flow_id: str, request: str, mode: Mode, workspace: Workspace | None = None,
          parent: str | None = None, depth: int = 0) -> dict[str, Any]:
    if depth > MAX_DEPTH:
        raise RunError(f"Demasiadas submáquinas anidadas (más de {MAX_DEPTH}).")
    workspace = workspace or current_workspace()
    flow = store.read(workspace, flow_id)
    missing = unsupported(flow)
    if missing:
        raise RunError(f"Estos bloques aún no tienen ejecutor: {', '.join(missing)}. Quítalos o espera a que lleguen.")
    run = {"id": uuid4().hex[:12], "flow": flow_id, "name": flow["name"], "version": flow["version"],
           "project": workspace.name, "root": str(workspace.root), "request": request, "mode": mode.value,
           "status": "en_marcha", "started": _now(), "next": 0, "session": None, "waiting": None,
           "steps": [{**step, "state": "pendiente", "output": ""} for step in flow["steps"]], "log": [],
           "parent": parent, "depth": depth}
    _save(run)
    _continue_in_background(run["id"])
    return run


def read(run_id: str) -> dict[str, Any]:
    path = _run_path(run_id)
    if not path.is_file():
        raise RunError(f"No existe la ejecución {run_id}.")
    return json.loads(path.read_text(encoding="utf-8"))


def recent(flow_id: str = "", limit: int = 10, project: str | None = None) -> list[dict[str, Any]]:
    """Las últimas ejecuciones. Con `project`, solo las de ese proyecto: dos proyectos pueden tener una máquina
    con el mismo nombre."""
    runs = []
    for path in _folder().glob("*.json") if _folder().is_dir() else []:
        try:
            runs.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue    # un archivo dañado no esconde las demás ejecuciones
    runs = [run for run in runs if (not flow_id or run["flow"] == flow_id)
            and (project is None or run.get("project") == project)]
    return sorted(runs, key=lambda run: run["started"], reverse=True)[:limit]


def decide(run_id: str, approved: bool, for_session: bool = False, notes: str = "") -> dict[str, Any]:
    """El usuario responde a lo que la ejecución está esperando: un permiso de función o una revisión humana. En una
    revisión puede añadir notas («aplica solo esto»): las ven el paso revisado y los siguientes."""
    notes = notes.strip()[:4000]
    with _lock:
        run = read(run_id)
        waiting = run["waiting"]
        if run["status"] != "esperando" or not waiting or waiting["type"] in ("pregunta", "subflujo"):
            raise RunError("Esta ejecución no está esperando ninguna decisión.")
        run["waiting"], run["status"] = None, "en_marcha"
        step = run["steps"][run["next"]]
        if waiting["type"] == "espera":
            _log(run, "El usuario " + ("da paso antes de tiempo" if approved else "para la máquina durante la espera"))
            if not approved:
                step["state"], run["status"] = "fallido", "detenida"
                _save(run)
                return run
            step["state"], step["output"] = "hecho", "Espera terminada."
            run["next"] += 1
        elif waiting["type"] == "revision":
            verdict_text = "aprobada" if approved else "rechazada"
            _log(run, f"Revisión de «{step['title'] or step['kind']}»: {verdict_text}"
                      + (f". Notas del usuario: {notes[:200]}" if notes else ""))
            if notes:
                step["notes"] = notes
            if not approved:
                step["state"], step["output"] = "fallido", step["output"] or "Rechazado por el usuario."
                run["status"] = "detenida"
                _save(run)
                return run
            if waiting.get("when") == "antes":
                step["state"], step["cleared"] = "pendiente", True    # se hace ahora, ya con su visto bueno
            else:
                step["state"], step["output"] = "hecho", step["output"] or "Aprobado por el usuario."
                if notes:
                    step["output"] += f"\n\nNotas del usuario al revisarlo: {notes}"
                run["next"] += 1
        _save(run)
    if waiting["type"] == "permiso":
        def reply(current: dict[str, Any]) -> dict[str, Any]:
            return assistant.resolve(_session_of(current), approved, for_session)
        _in_project(run_id, _resume_with, run_id, reply)
    else:
        _continue_in_background(run_id)
    return run


def answer(run_id: str, text: str) -> dict[str, Any]:
    """El usuario responde a la pregunta que AGRO le hizo en un paso de la máquina."""
    if not text.strip():
        raise RunError("Escribe la respuesta.")
    with _lock:
        run = read(run_id)
        if run["status"] != "esperando" or (run["waiting"] or {}).get("type") != "pregunta":
            raise RunError("Esta ejecución no está esperando ninguna respuesta.")
        run["waiting"], run["status"] = None, "en_marcha"
        _log(run, f"El usuario responde: {text[:200]}")
        _save(run)

    def reply(current: dict[str, Any]) -> dict[str, Any]:
        return assistant.send(text, Mode(current["mode"]), _session_of(current))
    _in_project(run_id, _resume_with, run_id, reply)
    return run


def stop(run_id: str) -> dict[str, Any]:
    with _lock:
        run = read(run_id)
        if run["status"] in FINISHED:
            return run
        child = (run["waiting"] or {}).get("child")
        run["status"], run["waiting"] = "detenida", None
        if _session_of(run):
            assistant.stop(_session_of(run))
        _log(run, "Detenida por el usuario")
        _save(run)
    if child:
        stop(child)     # la submáquina en marcha para con su madre
    return run


def resume(run_id: str) -> dict[str, Any]:
    """Sigue una ejecución cortada por un cierre de la app, o reintenta el paso que falló."""
    with _lock:
        run = read(run_id)
        if run["status"] not in ("interrumpida", "fallida"):
            raise RunError("Solo se reanudan ejecuciones interrumpidas o fallidas.")
        if not 0 <= run["next"] < len(run["steps"]):
            raise RunError("A esta ejecución no le queda ningún paso por hacer.")
        run["status"] = "en_marcha"
        run["steps"][run["next"]].update(state="pendiente", output="")
        _log(run, "Reanudada por el usuario")
        _save(run)
    _continue_in_background(run_id)
    return run


def recover() -> int:
    """Al arrancar la app, las ejecuciones que iban en marcha se quedaron a medias: se marcan para reanudarlas."""
    count = 0
    for path in _folder().glob("*.json") if _folder().is_dir() else []:
        with _lock:
            try:
                run = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if run["status"] != "en_marcha":
                continue
            run["status"] = "interrumpida"
            if run["next"] < len(run["steps"]):
                run["steps"][run["next"]]["state"] = "pendiente"
            _log(run, "Interrumpida al cerrarse AGRO")
            _save(run)
            count += 1
    return count


def wake_up(now: datetime | None = None) -> list[str]:
    """Sigue las ejecuciones cuya espera venció o cuya submáquina terminó. Lo llama el reloj de las máquinas."""
    now = now or datetime.now()
    woken = []
    for run in recent(limit=50):
        waiting = run.get("waiting") or {}
        if run["status"] != "esperando":
            continue
        if waiting.get("type") == "espera" and datetime.fromisoformat(waiting["until"]) <= now:
            if _settle(run["id"], "espera", True, "Espera terminada."):
                woken.append(run["id"])
        elif waiting.get("type") == "subflujo":
            try:
                child = read(waiting["child"])
            except RunError:
                child = {"name": waiting.get("name", "?"), "status": "fallida", "request": "", "steps": []}
            if child["status"] in FINISHED:
                summary = f"Submáquina «{child['name']}» {child['status']}.\n{_summary(child)}"
                if _settle(run["id"], "subflujo", child["status"] == "terminada", summary):
                    woken.append(run["id"])
    return woken


def _settle(run_id: str, kind: str, ok: bool, output: str) -> bool:
    """Cierra el paso que esperaba algo que no es el usuario (un plazo, una submáquina) y sigue o para."""
    with _lock:
        run = read(run_id)
        if run["status"] != "esperando" or (run["waiting"] or {}).get("type") != kind:
            return False    # alguien decidió a la vez
        step = run["steps"][run["next"]]
        run["waiting"] = None
        step["state"], step["output"] = ("hecho" if ok else "fallido"), output[:OUTPUT_LIMIT]
        _log(run, f"{step['title'] or step['kind']}: {step['state']}")
        if ok:
            run["status"], run["next"] = "en_marcha", run["next"] + 1
        else:
            run["status"] = "fallida"
        _save(run)
    if ok:
        _continue_in_background(run_id)
    return True


def _continue_in_background(run_id: str) -> None:
    _in_project(run_id, _advance, run_id)


def _in_project(run_id: str, work: Callable[..., None], *args: Any) -> None:
    """Corre `work` en otro hilo con el proyecto de la ejecución fijado, aunque el usuario cambie de proyecto."""
    run = read(run_id)
    workspace = Workspace(run["project"], Path(run["root"])) if run.get("root") else current_workspace()

    def task() -> None:
        with pinned(workspace):
            work(*args)
    threading.Thread(target=task, name=f"maquina-{run_id}", daemon=True).start()


def _advance(run_id: str) -> None:
    while True:
        with _lock:
            run = read(run_id)
            if run["status"] != "en_marcha":
                return
            if run["next"] >= len(run["steps"]):
                run["status"], run["finished"] = "terminada", _now()
                _log(run, "Máquina terminada")
                _save(run)
                return
            step = run["steps"][run["next"]]
            if not _reachable(run, step):
                step["state"] = "omitido"
                _log(run, f"{step['title'] or step['kind']}: omitido (su rama no se tomó)")
                run["next"] += 1
                _save(run)
                continue
            clearance = _clearance(run, step)
            if clearance:
                step["state"] = "esperando"
                run["status"], run["waiting"] = "esperando", {"type": "revision", "step": step["id"],
                                                              "when": "antes", "reason": clearance}
                _log(run, f"{step['title'] or step['kind']}: espera tu visto bueno antes de empezar")
                _save(run)
                return
            step["state"] = "en_marcha"
            _save(run)
        try:
            outcome = _execute(run, step)
        except (EngineError, ValueError, OSError) as error:
            outcome = {"state": "fallido", "output": str(error)}
        except Exception as error:      # noqa: BLE001 - la máquina nunca se queda colgada en «en_marcha»
            log.exception("Paso %s de la ejecución %s", step.get("id"), run_id)
            outcome = {"state": "fallido", "output": f"Error inesperado: {error}"}
        if not _record(run_id, outcome):
            return


def _record(run_id: str, outcome: dict[str, Any]) -> bool:
    """Apunta el resultado del paso en curso. Devuelve True si la ejecución puede seguir sola."""
    with _lock:
        current = read(run_id)
        if current["status"] == "detenida":
            return False
        step = current["steps"][current["next"]]
        if outcome["state"] == "fallido" and step.get("attempts", 0) < step.get("retries", 0):
            step["attempts"] = step.get("attempts", 0) + 1
            step.update(state="pendiente", output=outcome["output"][:OUTPUT_LIMIT])
            _log(current, f"{step['title'] or step['kind']}: falló, reintento {step['attempts']} de {step['retries']}")
            _save(current)
            return True
        if outcome["state"] == "hecho" and step["kind"] in AGENT and step.get("autonomy") == "review":
            outcome = {**outcome, "state": "esperando", "waiting": {"type": "revision", "step": step["id"],
                                                                    "when": "despues"}}
        step.update(state=outcome["state"], output=outcome["output"][:OUTPUT_LIMIT])
        if "branch" in outcome:
            step["branch"] = outcome["branch"]
        if outcome.get("session"):
            (step if step.get("fresh") else current)["session"] = outcome["session"]
        _log(current, f"{step['title'] or step['kind']}: {outcome['state']}")
        if outcome["state"] == "esperando":
            current["status"], current["waiting"] = "esperando", outcome["waiting"]
        elif outcome["state"] == "fallido":
            current["status"] = "fallida"
        else:
            current["next"] += 1
        _save(current)
        return current["status"] == "en_marcha"


def _session_of(run: dict[str, Any], step: dict[str, Any] | None = None) -> str | None:
    """Conversación con AGRO del paso: la de la máquina, o la suya propia si el paso pide contexto limpio."""
    step = step if step is not None else run["steps"][min(run["next"], len(run["steps"]) - 1)]
    return step.get("session") if step.get("fresh") else run["session"]


def _clearance(run: dict[str, Any], step: dict[str, Any]) -> str:
    """Motivo para pedir el visto bueno del usuario antes de empezar un paso, o vacío si puede empezar ya."""
    executor = step.get("executor", "AGRO")
    deciding_elsewhere = step["kind"] in DECIDERS and executor.startswith(store.API_PREFIX)
    if (step["kind"] not in AGENT and not deciding_elsewhere) or step.get("cleared"):
        return ""
    if step.get("autonomy") == "human":
        return "Este paso exige tu decisión antes de empezar."
    if executor != "AGRO" and verdict(Mode(run["mode"]), Risk.EXTERNAL) is Verdict.ASK:
        return f"Este paso lo hace {executor}, fuera de AGRO."
    return ""


def _reachable(run: dict[str, Any], step: dict[str, Any]) -> bool:
    """Un paso se hace si le llega al menos una conexión viva: de un paso hecho y, si viene de una condición,
    por la rama que salió."""
    if not step["needs"]:
        return True
    by_id = {item["id"]: item for item in run["steps"]}
    for need in step["needs"]:
        source = by_id[need]
        if source["state"] != "hecho":
            continue
        if source["kind"] not in DECIDERS or step.get("when", {}).get(need) == source.get("branch"):
            return True
    return False


def _execute(run: dict[str, Any], step: dict[str, Any]) -> dict[str, Any]:
    kind = step["kind"]
    if kind in PASS:
        return {"state": "hecho", "output": ""}
    if kind == "review":
        return {"state": "esperando", "output": "", "waiting": {"type": "revision", "step": step["id"]}}
    if kind == "subflow":
        target = str(step.get("target", ""))
        if not target:
            return {"state": "fallido", "output": "El bloque Subflujo no dice qué máquina ejecutar."}
        done = [item for item in run["steps"] if item["state"] == "hecho" and item["output"]]
        request = f"{run['request']}\n\nResultado anterior: {done[-1]['output'][:2000]}" if done else run["request"]
        root = Path(run["root"]) if run.get("root") else current_workspace().root
        child = start(target, request, Mode(run["mode"]), Workspace(run["project"], root), run["id"],
                      run.get("depth", 0) + 1)
        return {"state": "esperando", "output": "", "waiting": {"type": "subflujo", "step": step["id"],
                                                                "child": child["id"], "name": child["name"]}}
    if kind == "wait":
        until = datetime.now() + timedelta(seconds=int(step.get("timeout", 600)))
        return {"state": "esperando", "output": "", "waiting": {"type": "espera", "step": step["id"],
                                                                "until": until.isoformat(timespec="seconds")}}
    if kind == "memory":
        query = step.get("instructions") or run["request"]
        hits = search(brain_index(), query, scope(run["project"], "todo"), limit=6)
        return {"state": "hecho", "output": "\n".join(f"- {hit.key}: {hit.title}" for hit in hits) or "Nada."}
    if kind == "memory_write":
        if verdict(Mode(run["mode"]), Risk.MEMORY) is Verdict.BLOCK:
            return {"state": "fallido", "output": "El modo «Solo lectura» no deja escribir en el cerebro."}
        page = new_page("sesion", f"Máquina {run['name']} {run['id'][:6]}", description="Traza de una ejecución.",
                        body=_summary(run), tags=["maquina"])
        brain_index().store.save(project_of(run["project"]), page, author="asistente")
        brain_index().fresh()
        return {"state": "hecho", "output": f"Traza guardada como {page.id}."}
    executor = step.get("executor", "AGRO")
    if executor.startswith(store.API_PREFIX) and kind in AGENT | DECIDERS:
        if verdict(Mode(run["mode"]), Risk.EXTERNAL) is Verdict.BLOCK:     # el proyecto saldría del PC
            return {"state": "fallido", "output": f"El modo de permisos no deja mandar este paso a {executor}."}
        try:
            with providers.using(executor.removeprefix(store.API_PREFIX)):
                return _ask_agro(run, step)
        except providers.ProviderError as error:
            return {"state": "fallido", "output": str(error)}
    if executor != "AGRO" and kind in AGENT:
        if verdict(Mode(run["mode"]), Risk.EXTERNAL) is Verdict.BLOCK:
            return {"state": "fallido", "output": f"El modo de permisos no deja encargar trabajo a {executor}."}
        root = Path(run["root"]) if run.get("root") else current_workspace().root
        try:
            _, output = crews.delegate_best(_agent_prompt(run, step), Mode(run["mode"]), root,
                                            int(step.get("timeout", 600)), preferred=executor)
        except crews.NobodyAvailable as error:      # sin crédito en ninguna: sigue AGRO en local
            log.info("Paso %s: %s", step.get("id"), error)
            prepare_principal()
            result = _ask_agro(run, step)
            result["output"] = f"{str(error).splitlines()[0]} Lo ha hecho AGRO en local.\n{result.get('output', '')}"
            return result
        return {"state": "hecho", "output": output}
    prepare_principal()
    return _ask_agro(run, step)


def _ask_agro(run: dict[str, Any], step: dict[str, Any]) -> dict[str, Any]:
    """El paso lo hace AGRO (o un proveedor por API). Si pasa de su límite de tiempo, se le pide parar."""
    session = _session_of(run, step) or uuid4().hex
    limit = int(step.get("timeout", 0) or 0)
    expired = threading.Event()

    def expire() -> None:
        expired.set()
        assistant.stop(session)
    timer = threading.Timer(limit, expire) if limit > 0 else None
    if timer:
        timer.daemon = True
        timer.start()
    try:
        if step["kind"] in DECIDERS:   # se decide leyendo, sin cambiar nada
            turn = assistant.send(_decision_prompt(run, step), Mode.READ_ONLY, session)
        else:
            turn = assistant.send(_agent_prompt(run, step), Mode(run["mode"]), session)
    finally:
        if timer:
            timer.cancel()
    if expired.is_set() and turn.get("reply") == assistant.STOPPED:
        return {"state": "fallido", "output": f"Se pasó de su límite de {limit} s y se paró.",
                "session": turn["session"]}
    return {**_from_turn(turn, step), "session": turn["session"]}


def _resume_with(run_id: str, reply: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Continúa el paso de agente que esperaba al usuario con lo que devuelve `reply` (su permiso o su respuesta)."""
    run = read(run_id)
    step = run["steps"][run["next"]]
    executor = step.get("executor", "AGRO")
    model = providers.using(executor.removeprefix(store.API_PREFIX)) if executor.startswith(store.API_PREFIX) \
        else nullcontext()
    try:
        with model:
            outcome = _from_turn(reply(run), step)
    except (EngineError, ValueError) as error:
        outcome = {"state": "fallido", "output": str(error)}
    if _record(run_id, outcome):
        _continue_in_background(run_id)


def _from_turn(turn: dict[str, Any], step: dict[str, Any]) -> dict[str, Any]:
    if turn["pending"]:
        return {"state": "esperando", "output": "", "waiting": {"type": "permiso", "pending": turn["pending"]}}
    if turn.get("question"):
        return {"state": "esperando", "output": "", "waiting": {"type": "pregunta", "question": turn["question"]}}
    reply = turn["reply"] or ""
    if step["kind"] not in DECIDERS:
        return {"state": "hecho", "output": reply}
    options = step.get("options", [])
    first_line = reply.strip().splitlines()[0].strip(" .:*-").lower() if reply.strip() else ""
    if step["kind"] == "condition":
        word = re.match(r"\W*(\w+)", first_line)
        chosen = store.branch(word.group(1)) if word else ""
    else:
        by_length = sorted(options, key=len, reverse=True)   # palabra entera: «a» no casa con «analizando»
        chosen = next((option for option in by_length
                       if re.match(rf"{re.escape(option.lower())}(?![\w])", first_line)), "")
    if not chosen:
        expected = "Sí o No" if step["kind"] == "condition" else " / ".join(options)
        return {"state": "fallido",
                "output": f"No se pudo decidir: la respuesta no empieza por {expected}. {reply[:300]}"}
    return {"state": "hecho", "output": reply, "branch": chosen}


def _agent_prompt(run: dict[str, Any], step: dict[str, Any]) -> str:
    done = [item for item in run["steps"] if item["state"] == "hecho" and item["output"]]
    previous = "\n".join(f"- {item['title'] or item['kind']}: {item['output'][:600]}" for item in done)
    framing = (f"Estás ejecutando el paso «{step['title']}» de la máquina «{run['name']}».\n"
               f"Petición del usuario: {run['request']}\n")
    if step.get("notes"):
        framing += f"Notas del usuario al revisar este paso (manda lo que diga): {step['notes']}\n"
    design = step.get("prompt") or {}
    if design.get("template") or design.get("system"):
        values = {"task": run["request"], "previous_output": done[-1]["output"][:4000] if done else "",
                  "constraints": step.get("instructions", ""), "output_contract": design.get("format", ""),
                  "memory": _memory_for(run, step) if design.get("memory") else ""}
        filled = re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda match: values.get(match.group(1), ""),
                        design.get("template", ""))
        parts = [framing, design.get("system", ""), filled]
        if design.get("format"):
            parts.append(f"Formato de salida: {design['format']}.")
        return "\n\n".join(part for part in parts if part.strip())
    return (framing + f"Instrucciones del paso: {step.get('instructions') or step['title']}\n"
            f"Resultados de los pasos anteriores:\n{previous or '- ninguno'}\n"
            "Haz solo este paso. Termina con un resumen breve de lo hecho y la evidencia.")


def _memory_for(run: dict[str, Any], step: dict[str, Any]) -> str:
    hits = search(brain_index(), f"{run['request']} {step.get('instructions', '')}", scope(run["project"], "todo"),
                  limit=6)
    return "\n".join(f"- {hit.key}: {hit.title} · {hit.description}" for hit in hits) or "nada relacionado"


def _decision_prompt(run: dict[str, Any], step: dict[str, Any]) -> str:
    previous = "\n".join(f"- {item['title'] or item['kind']}: {item['output'][:600]}" for item in run["steps"]
                         if item["state"] == "hecho" and item["output"])
    if step["kind"] == "condition":
        how = "Empieza tu respuesta con Sí o con No y luego da el motivo en una línea."
    else:
        how = (f"Elige una de estas opciones: {', '.join(step.get('options', []))}. Escribe en la primera línea solo "
               "la opción elegida, tal cual, y en la segunda el motivo.")
    return (f"Decide «{step['title']}» en la máquina «{run['name']}».\n"
            f"Petición del usuario: {run['request']}\n"
            f"Pregunta: {step.get('instructions') or step['title']}\n"
            f"Resultados de los pasos anteriores:\n{previous or '- ninguno'}\n"
            f"Puedes leer para comprobarlo. {how}")


def _summary(run: dict[str, Any]) -> str:
    lines = [f"Petición: {run['request']}", ""]
    lines += [f"- {step['title'] or step['kind']} ({step['state']}): {step['output'][:500]}" for step in run["steps"]]
    return "\n".join(lines)


def _log(run: dict[str, Any], text: str) -> None:
    run["log"].append({"at": _now(), "text": text})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _folder() -> Path:
    return load_settings().data_dir / "ejecuciones"


def _save(run: dict[str, Any]) -> None:
    """Escritura atómica: quien lea la ejecución mientras avanza nunca ve un archivo a medias."""
    _folder().mkdir(parents=True, exist_ok=True)
    target = _run_path(run["id"])
    partial = target.with_suffix(".tmp")
    partial.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    partial.replace(target)


def _run_path(run_id: str) -> Path:
    """Las ejecuciones se llaman con 12 cifras hexadecimales: nada más puede salir de su carpeta."""
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise RunError(f"Identificador de ejecución no válido: {run_id!r}")
    return _folder() / f"{run_id}.json"
