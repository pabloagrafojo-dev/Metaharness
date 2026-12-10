"""Órdenes de trabajo: el papel que se pasan las cuadrillas, guardado en el cerebro del proyecto.

Una orden lleva el objetivo, el criterio de terminado y el historial de cada fase: quién construyó, quién
revisó, qué dijo AGRO. Las reglas del ciclo se cumplen aquí, no en la buena voluntad del modelo:
- nadie revisa lo que escribió: quien construye o corrige queda fuera de las revisiones de esa orden;
- la revisión se hace en Solo lectura, para que el revisor proponga y no toque;
- la corrección vuelve a quien construyó; si se quedó sin crédito, a la siguiente que programe;
- AGRO también construye como arquitecto y desarrollador full stack; otra cuadrilla revisa su entrega;
- lo que necesita al usuario se le anota como duda y la obra sigue con lo que no dependa de ello.
Cada paso queda en el historial de la orden y en el registro de obra del proyecto."""
from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from ..app import atomic, processes
from ..app.config import load_settings
from ..brain import doubts
from ..brain.pages import Page, new_page
from ..brain.service import brain_index, project_of
from ..brain.store import BrainError
from ..policy.modes import Mode
from . import crews, logbook

AUTHOR = "agro"
PHASES = ("construir", "revisar", "corregir")
VERDICTS = ("aceptar", "devolver", "preguntar_al_usuario")
ENTRY_LIMIT = 4_000          # lo que se guarda de cada informe; lo completo vuelve a AGRO
ORDER_LIMIT = 9_000          # lo que viaja de la orden en cada encargo
STATE_KEYS = ("Fase", "Escribieron", "Revisaron", "Complementaron", "Ronda", "Pendiente")
PEOPLE = ("Escribieron", "Revisaron", "Complementaron")
STATE_LINE = re.compile(r"^(Fase|Escribieron|Revisaron|Complementaron|Ronda|Pendiente): ?(.*)$", re.MULTILINE)
LEDGER_FILE = "ordenes.json"     # estado con autoridad de cada orden, fuera del cerebro (que pueden tocar otros)
_ledger_lock = threading.RLock()

REVIEW_TASK = (
    "Revisa el trabajo de esta orden sin cambiar nada: mira los cambios (van al final de este encargo) y "
    "compáralos con "
    "el objetivo y el criterio de terminado. Entrega una lista de hallazgos, cada uno con archivo y línea, "
    "gravedad (bloquea, importante, menor) y la corrección o mejora que propones. Si todo está bien, dilo y di "
    "cómo lo has comprobado. Termina con una línea «Veredicto: aceptar» o «Veredicto: devolver»."
)
VERDICT_LINE = re.compile(r"veredicto\s*[:：]", re.IGNORECASE)
REVIEW_TRIES = 3            # si una revisora falla o deja el informe a medias, pasa a la siguiente
BUILD_TASK = "Haz el trabajo de esta orden hasta cumplir el criterio de terminado y compruébalo."
FIX_TASK = ("Corrige el trabajo de esta orden según las revisiones y el veredicto de AGRO que están en su "
            "historial. Corrige solo lo señalado y vuelve a comprobarlo con el criterio de terminado.")


class OrderError(ValueError):
    """La orden no existe o lo pedido rompe las reglas del ciclo."""


def _brain(project: str) -> str:
    return project_of(project)


def open_order(project: str, title: str, objective: str, done_when: str, files: str = "") -> Page:
    page = new_page("orden", title, description=f"Orden de trabajo: {objective[:150]}", tags=["orden"],
                    status="borrador", body=(
                        f"## Encargo\nObjetivo: {_quote(objective)}\nTerminado cuando: {_quote(done_when)}\n"
                        f"Archivos: {_quote(files) or 'los que haga falta, dentro del proyecto'}\n\n"
                        f"{_render(_fresh())}\n## Historial\n"))
    store = brain_index().store
    try:
        store.read(_brain(project), page.id)
    except BrainError:
        store.write(_brain(project), page, AUTHOR)
        with _ledger_lock:
            ledger = _ledger()
            ledger[f"{_brain(project)}/{page.id}"] = _fresh()
            atomic.write_json(_ledger_path(), ledger)
        brain_index().fresh()
        logbook.note(project, f"Orden abierta: {page.id} «{title}».")
        return page
    raise OrderError(f"Ya hay una orden {page.id}: ábrela con otro título o sigue esa.")


def _fresh() -> dict:
    return {"Fase": "construir", "Escribieron": [], "Revisaron": [], "Complementaron": [], "Ronda": 1,
            "Pendiente": "", "Revisado": ""}


def _quote(text: str) -> str:
    """Campos del encargo en una sola sección: sin encabezados ni líneas que parezcan del estado."""
    text = _escape(text)
    return re.sub(r"^(Fase|Escribieron|Revisaron|Complementaron|Ronda|Pendiente):", r"· \1:", text,
                  flags=re.MULTILINE)


def load(project: str, order_id: str) -> Page:
    try:
        page = brain_index().store.read(_brain(project), order_id.rsplit("/", 1)[-1])
    except BrainError as error:
        raise OrderError(f"No existe la orden {order_id} en este proyecto.") from error
    if page.type != "orden":
        raise OrderError(f"{order_id} no es una orden de trabajo.")
    return page


# --- Estado de la orden ----------------------------------------------------------------------------------------
# La sección «## Estado» de la página es solo una vista. El estado que manda (fase, quién escribió, quién revisó,
# ronda, duda pendiente y la huella del trabajo revisado) vive en data/ordenes.json, que solo escribe este
# módulo: ni un texto del encargo ni una cuadrilla que edite la página del cerebro pueden falsificar su revisión.

def _ledger_path() -> Path:
    return load_settings().data_dir / LEDGER_FILE


def _ledger() -> dict[str, dict]:
    try:
        data = json.loads(_ledger_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise OrderError(f"No se puede leer {LEDGER_FILE} ({error}); no se toca ninguna orden hasta arreglarlo.") \
            from error
    return data if isinstance(data, dict) else {}


def _from_markdown(page: Page) -> dict:
    """Órdenes anteriores a data/ordenes.json: su estado se toma una vez de la página."""
    section = _section(page.body)
    found = {key: value.strip() for key, value in STATE_LINE.findall(section)}
    record: dict = {key: [n.strip() for n in found.get(key, "").split(",") if n.strip()] for key in PEOPLE}
    record["Fase"] = found.get("Fase", "construir") or "construir"
    try:
        record["Ronda"] = max(1, int(found.get("Ronda", "1") or 1))
    except ValueError:
        record["Ronda"] = 1
    record["Pendiente"] = found.get("Pendiente", "")
    record["Revisado"] = ""
    return record


def _record(project: str, page: Page) -> dict:
    with _ledger_lock:
        record = _ledger().get(f"{_brain(project)}/{page.id}")
    return dict(record) if record else _from_markdown(page)


def state(project: str, page: Page) -> dict[str, str]:
    """El estado como texto, como se ve en la página."""
    record = _record(project, page)
    return {key: (", ".join(record.get(key, [])) if key in PEOPLE else str(record.get(key, ""))) for key in STATE_KEYS}


def names(project: str, page: Page, key: str) -> list[str]:
    return list(_record(project, page).get(key, []))


def _section(body: str) -> str:
    """El texto entre «## Estado» y «## Historial» (los dos primeros: el encargo va escapado y el historial va
    después)."""
    start = body.find("\n## Estado\n")
    end = body.find("\n## Historial", start + 1) if start >= 0 else -1
    return body[start + 1:end] if start >= 0 and end > start else ""


def _render(record: dict) -> str:
    lines = [f"{key}: {', '.join(record[key]) if key in PEOPLE else record.get(key, '')}" for key in STATE_KEYS]
    return "## Estado\n" + "\n".join(lines) + "\n(Vista del estado: lo lleva AGRO aparte; editar estas líneas no " \
        "cambia la orden.)\n"


def _with_state(body: str, record: dict) -> str:
    section = _section(body)
    if section:
        start = body.find(section)
        return body[:start] + _render(record) + body[start + len(section):]
    head, mark, rest = body.partition("\n## Historial")
    return f"{head.rstrip()}\n\n{_render(record)}{mark}{rest}" if mark else f"{body.rstrip()}\n\n{_render(record)}"


def _escape(text: str) -> str:
    """Un texto ajeno (encargo, informes) no puede abrir secciones de la orden: sus encabezados bajan de nivel."""
    return re.sub(r"^(\s{0,3})#{1,2}(?=\s)", r"\1###", text.strip(), flags=re.MULTILINE)


def _save(project: str, page: Page, phase: str | None = None, add: tuple[str, str] | None = None,
          entry: str = "", next_round: bool = False, status: str | None = None, pending: str | None = None,
          clear: tuple[str, ...] = (), reviewed: str | None = None, base: str | None = None) -> Page:
    key = f"{_brain(project)}/{page.id}"
    with _ledger_lock:
        ledger = _ledger()
        record = dict(ledger.get(key) or _from_markdown(page))
        for field_name in clear:
            record[field_name] = []
        if pending is not None:
            record["Pendiente"] = pending
        if phase:
            record["Fase"] = phase
        if add:
            field_name, name = add
            if name not in record.setdefault(field_name, []):
                record[field_name] = [*record[field_name], name]
        if next_round:
            record["Ronda"] = int(record.get("Ronda", 1)) + 1
        if reviewed is not None:
            record["Revisado"] = reviewed
        if base and not record.get("Base"):      # el commit del que partió la obra: el diff se saca desde ahí
            record["Base"] = base
        body = page.body.rstrip() + ("\n\n" + entry.strip() + "\n" if entry else "\n")
        page = replace(page, body=_with_state(body, record), status=status or page.status)
        brain_index().store.write(_brain(project), page, AUTHOR)
        ledger[key] = record
        atomic.write_json(_ledger_path(), ledger)
    brain_index().fresh()
    if entry:
        logbook.note(project, f"{page.id}: {entry.splitlines()[0].removeprefix('### ').rsplit(' · ', 1)[0]}.")
    return page


DOC_SUFFIXES = (".md", ".markdown", ".txt", ".rst")
ANY_FILES = "los que haga falta, dentro del proyecto"


def _is_doc(path: str) -> bool:
    """Documentación: retocarla después de la revisión no cambia lo que se revisó del código."""
    return path.lower().endswith(DOC_SUFFIXES) or path.startswith(("docs/", "doc/"))


def _scope(page: Page) -> tuple[str, ...]:
    """Las rutas de la línea «Archivos» de la orden (carpetas con / o archivos). Vacío: todo el proyecto."""
    match = re.search(r"^Archivos: ?(.*)$", page.body, re.MULTILINE)
    if not match or ANY_FILES in match.group(1):
        return ()
    found = []
    for part in re.split(r"[,;]|\s+y\s+", match.group(1)):
        part = part.strip().strip("`'\"«»").replace("\\", "/").removeprefix("./")
        if part and " " not in part and part not in (".", "/"):
            found.append(part)
    return tuple(found)


def scope_of(project: str, order_id: str) -> tuple[str, ...]:
    """Los archivos de una orden, para no lanzar a la vez dos construcciones que se pisen."""
    return _scope(load(project, order_id))


def _in_scope(path: str, scope: tuple[str, ...]) -> bool:
    return not scope or any(path == item.rstrip("/") or path.startswith(item.rstrip("/") + "/") for item in scope)


def _fingerprint(workspace: Path | None, scope: tuple[str, ...] = ()) -> str:
    """Huella del código tal como está en disco: el contenido de cada archivo de la orden (o de todo el proyecto
    si la orden no los dice), sin la documentación. No cambia al hacer commit de lo revisado, ni al retocar un
    .md, ni porque otra orden toque otros archivos; sí en cuanto cambia una línea del código revisado."""
    if workspace is None:
        return ""
    from ..tools.git import SAFE_CONFIG, SAFE_ENV

    def git(*arguments: str, stdin: str | None = None) -> str | None:
        try:
            done = processes.run(["git", *SAFE_CONFIG, *arguments], cwd=workspace,
                                 **({"input": stdin} if stdin is not None else {}),
                                 env=processes.child_environment(SAFE_ENV), capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=60)
        except (OSError, processes.subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if listed is None:
        return ""
    paths = sorted({path for path in listed.split("\0") if path and not _is_doc(path) and _in_scope(path, scope)})
    present = [path for path in paths if (workspace / path).is_file()]
    blobs = git("hash-object", "--stdin-paths", stdin="\n".join(present) + "\n") if present else ""
    if blobs is None:
        return ""
    contents = dict(zip(present, blobs.split(), strict=False))
    seen = "\n".join(f"{path} {contents.get(path, '-')}" for path in paths)
    return hashlib.sha256(seen.encode("utf-8")).hexdigest()[:16]


def _entry(title: str, text: str) -> str:
    when = datetime.now().strftime("%d/%m %H:%M")
    text = _escape(text)
    if len(text) > ENTRY_LIMIT:
        text = text[:ENTRY_LIMIT] + "\n[…recortado]"
    return f"### {title} · {when}\n{text}"


def _brief(project: str, page: Page, instruction: str, notes: str) -> str:
    """El encargo: la orden entera (para quien no tiene el cerebro) y qué toca hacer en esta fase."""
    order = page.body if len(page.body) <= ORDER_LIMIT else page.body[:2000] + "\n[…]\n" + page.body[-6000:]
    extra = f"\nIndicaciones de AGRO: {notes.strip()}" if notes.strip() else ""
    return (f"Orden de trabajo {_brain(project)}/{page.id} («{page.title}»). Si tienes el cerebro de AGRO, "
            f"está ahí con brain_read.\n\n{order}\n\n--- Qué te toca ---\n{instruction}{extra}")


DIFF_LIMIT = 14_000
NEW_FILE_LIMIT = 40_000       # archivos nuevos que se copian enteros al revisor


def _head(workspace: Path) -> str:
    from ..tools.git import SAFE_CONFIG, SAFE_ENV
    try:
        done = processes.run(["git", *SAFE_CONFIG, "rev-parse", "HEAD"], cwd=workspace,
                             env=processes.child_environment(SAFE_ENV), capture_output=True, text=True, timeout=15)
    except (OSError, processes.subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _changes(workspace: Path, base: str = "", scope: tuple[str, ...] = ()) -> str:
    """Lo que ha cambiado en el proyecto, para que el revisor lo tenga sin ejecutar nada (en Solo lectura, a
    algunos arneses no se les deja lanzar ni `git diff`). Incluye los archivos nuevos sin seguimiento y dice
    claramente si git no ha podido sacar los cambios, en vez de entregar un diff vacío."""
    from ..tools.git import SAFE_CONFIG, SAFE_ENV, SECRET_PATHSPECS

    def git(*arguments: str) -> str | None:
        try:
            done = processes.run(["git", *SAFE_CONFIG, *arguments], cwd=workspace,
                                 env=processes.child_environment(SAFE_ENV), capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=30)
        except (OSError, processes.subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 else None
    where = [*(scope or (".",)), *SECRET_PATHSPECS]      # solo los archivos de la orden, si los dice
    status = git("status", "--short", "--untracked-files=all", "--", *where)
    # Desde el commit en que empezó la orden: si quien construyó hizo commit, el revisor sigue viendo su trabajo
    diff = git("diff", "--no-ext-diff", "--no-textconv", base or "HEAD", "--", *where)
    if status is None or diff is None:
        return ("\n\n--- Cambios en el proyecto ---\nAGRO no pudo sacar los cambios con git (¿no es un repositorio "
                "o no hay commits?). Revisa los archivos del encargo directamente.")
    if not status and not diff:
        return ""
    new_files = []
    for line in status.splitlines():
        if line.startswith("?? "):
            path = workspace / line[3:].strip().strip('"')
            if path.is_file() and path.stat().st_size <= NEW_FILE_LIMIT:
                text = path.read_text(encoding="utf-8", errors="replace")
                new_files.append(f"+++ {line[3:].strip()} (nuevo)\n{text}")
    whole = "\n\n".join(filter(None, [diff, *new_files]))
    if len(whole) > DIFF_LIMIT:
        whole = whole[:DIFF_LIMIT] + "\n[…cambios recortados; pide a AGRO el resto si lo necesitas]"
    return f"\n\n--- Cambios en el proyecto (git status y git diff, sacados por AGRO) ---\n{status}\n\n{whole}"


def assign(project: str, order_id: str, phase: str, workspace: Path, mode: Mode, timeout_s: int,
           crew: str = "", notes: str = "") -> str:
    """Encarga una fase de la orden a la cuadrilla adecuada y lo apunta en el historial."""
    if phase not in PHASES:
        raise OrderError(f"Fase desconocida: {phase}. Hay: {', '.join(PHASES)}.")
    page = load(project, order_id)
    current = state(project, page)
    if current["Fase"] == "cerrada":
        raise OrderError("La orden está cerrada. Abre otra para seguir.")
    writers = tuple(names(project, page, "Escribieron"))
    if phase == "revisar":
        return _review(project, page, workspace, timeout_s, crew, notes, writers)
    if current["Fase"] in ("construir (AGRO)", "corregir (AGRO)") and crew != crews.LOCAL:
        raise OrderError("AGRO tiene esta fase entre manos: primero «entregar» con orden_de_trabajo.")
    if phase == "corregir":
        if not writers:
            raise OrderError("Aún no ha construido nadie: no hay nada que corregir.")
        crew = crew or writers[0]          # vuelve a quien cargó con la tarea (AGRO incluido)
        instruction = FIX_TASK
    else:
        instruction = BUILD_TASK
    if crews.proposes_only(mode) and crew != crews.LOCAL:
        raise OrderError("En «Solo lectura» o «Preguntar siempre» una cuadrilla no puede construir ni corregir: "
                         "nadie aprueba cada cambio desde su consola. Pide al usuario pasar a «Aceptar ediciones» o "
                         "«Automático» para esta orden, o hazlo tú (cuadrilla AGRO) con sus permisos.")
    page = _save(project, page, phase, status="borrador", clear=("Revisaron", "Complementaron"), reviewed="",
                 base=_head(workspace))
    if crew == crews.LOCAL:
        return _local_turn(project, page, phase, instruction, "AGRO se encarga como arquitecto y full stack.")
    try:
        who, report = crews.delegate_best(_brief(project, page, instruction, notes), mode, workspace, timeout_s,
                                          specialty="" if crew else "programar", demanding=True, preferred=crew)
    except crews.NobodyAvailable as error:      # le toca a AGRO: por el reparto o porque nadie más puede
        return _local_turn(project, page, phase, instruction, str(error).splitlines()[0])
    page = _save(project, page, "revisar", ("Escribieron", who),
                 _entry(f"{'Corrección' if phase == 'corregir' else 'Construcción'} de {who}", report),
                 next_round=phase == "corregir")
    return f"{who} ha terminado la fase «{phase}». Ahora toca revisar con otra cuadrilla.\n{report}"


def _local_turn(project: str, page: Page, phase: str, instruction: str, reason: str) -> str:
    _save(project, page, f"{phase} (AGRO)", ("Escribieron", crews.LOCAL),
          _entry(f"{'Corrección' if phase == 'corregir' else 'Construcción'} de AGRO, en local", reason),
          next_round=phase == "corregir")
    return (f"{reason}\nTe toca a ti: {instruction} Cuando acabes, «entregar» con orden_de_trabajo: qué "
            "cambiaste y cómo lo comprobaste. Luego lo revisará otra cuadrilla, nunca tú.")


def _review(project: str, page: Page, workspace: Path, timeout_s: int, crew: str, notes: str,
            writers: tuple[str, ...]) -> str:
    phase = state(project, page)["Fase"]
    if not writers:
        raise OrderError("Aún no ha construido nadie: no hay nada que revisar.")
    if phase in ("construir (AGRO)", "corregir (AGRO)"):
        raise OrderError("AGRO aún no ha entregado su trabajo: primero «entregar» con orden_de_trabajo.")
    if crew in writers:
        raise OrderError(f"{crew} no puede hacer esta revisión: nadie revisa su propio trabajo, y AGRO verifica "
                         "aparte, con «veredicto».")
    if crew == crews.LOCAL:
        if not notes.strip():
            raise OrderError("Documenta la revisión de AGRO con criterios, hallazgos y comprobaciones.")
        _save(project, page, "verificar", ("Revisaron", crew), _entry("Revisión de AGRO", notes),
              reviewed=_fingerprint(workspace, _scope(page)))
        return "Revisión independiente de AGRO registrada. Falta el veredicto."
    fingerprint = _fingerprint(workspace, _scope(page))
    brief = (_brief(project, page, REVIEW_TASK, notes)
             + _changes(workspace, _record(project, page).get("Base", ""), _scope(page)))
    skip = writers if crew == "OpenCode" else (*writers, "OpenCode")
    for attempt in range(REVIEW_TRIES):
        chosen = crew or _next_reviewer(skip)
        try:
            who, report = crews.delegate_best(brief, Mode.READ_ONLY, workspace, timeout_s, specialty="revisar",
                                              demanding=True, preferred=chosen, skip=skip)
        except crews.NobodyAvailable as error:
            reason = str(error).splitlines()[0]
            _save(project, page, entry=_entry("Revisión: nadie disponible", reason))
            if crews.LOCAL in writers:
                raise OrderError(f"{reason} Escribiste tú parte de esta orden y no puedes revisarla: sigue con otra "
                                 "cosa y reintenta cuando vuelva el crédito, o anota la decisión al usuario con "
                                 "«veredicto» preguntar_al_usuario.") from error
            raise crews.NobodyAvailable(
                f"{reason} Revisa tú, de forma independiente (diff y pruebas), y registra esa revisión con "
                "orden_encargar fase «revisar», cuadrilla «AGRO» e indicaciones con criterios, hallazgos y "
                "comprobaciones. Después, el veredicto.") from error
        except crews.CrewError as error:     # le denegaron un permiso, falló…: la revisión pasa a la siguiente
            if not chosen or attempt == REVIEW_TRIES - 1 or not _next_reviewer((*skip, chosen)):
                raise
            page = _save(project, page, entry=_entry(f"Revisión fallida de {chosen}", str(error).splitlines()[0]))
            skip, crew = (*skip, chosen), ""
            continue
        if (who != "OpenCode" and not VERDICT_LINE.search(report) and attempt < REVIEW_TRIES - 1
                and _next_reviewer((*skip, who))):        # a medias y hay otra revisora: que lo haga ella
            page = _save(project, page, entry=_entry(f"Revisión incompleta de {who}", "Sin línea de veredicto: "
                                                     "se trata como a medias y pasa a otra revisora.\n"
                                                     + report[-1500:]))
            skip, crew = (*skip, who), ""
            continue
        break
    complementary = who == "OpenCode"
    _save(project, page, None if complementary else "verificar",
          ("Complementaron" if complementary else "Revisaron", who), _entry(f"Revisión de {who}", report),
          reviewed=None if complementary else fingerprint)
    if complementary:
        return f"Revisión complementaria de OpenCode. Falta la revisión principal y el veredicto.\n{report}"
    return f"Revisión de {who} (en Solo lectura, sin cambios):\n{report}"


def _next_reviewer(skip: tuple[str, ...]) -> str:
    """La primera revisora del reparto, para saber a quién se le encarga (y saltarla si falla)."""
    for name in crews.candidates("revisar", Mode.READ_ONLY, True, skip):
        return "" if name == crews.LOCAL else name
    return ""


def verdict(project: str, order_id: str, decision: str, text: str, workspace: Path | None = None) -> str:
    """El veredicto de AGRO tras comprobarlo él mismo. Solo se acepta lo revisado por alguien que no lo escribió y
    tal como se revisó: si el trabajo cambió después de la revisión, hay que volver a revisarlo."""
    decision = "preguntar_al_usuario" if decision == "preguntar_a_" + "pablo" else decision   # nombre antiguo
    if decision not in VERDICTS:
        raise OrderError(f"Veredicto desconocido: {decision}. Hay: {', '.join(VERDICTS)}.")
    page = load(project, order_id)
    record = _record(project, page)
    if record["Fase"] == "cerrada":
        raise OrderError("La orden está cerrada.")
    if not text.strip():
        raise OrderError("Documenta la evidencia del veredicto.")
    if not record["Escribieron"]:
        raise OrderError("Aún no ha construido nadie: no hay nada que juzgar.")
    if decision == "preguntar_al_usuario":
        return ask_user(project, page, text)
    waiting = record["Fase"] == "esperando al usuario"
    if waiting and _open_doubt(project, record["Pendiente"]):
        raise OrderError(f"La orden espera al usuario ({record['Pendiente']}); sigue con otra cosa hasta que conteste.")
    if decision == "aceptar":
        _require_review(project, page)
        if record["Fase"] != "verificar" and not waiting:
            raise OrderError("La ronda actual aún no está lista para aceptar: falta su revisión.")
        now = _fingerprint(workspace, _scope(page))
        if record.get("Revisado") and now and now != record["Revisado"]:
            raise OrderError("El código ha cambiado desde que se revisó: encarga otra revisión antes de aceptar. "
                             "(Retocar documentación, hacer commit de lo revisado o cambios de otras órdenes en "
                             "otros archivos no cuentan.)")
    phase = {"aceptar": "cerrar", "devolver": "corregir"}[decision]
    _save(project, page, phase, entry=_entry(f"Veredicto de AGRO: {decision}", text), pending="")
    follow = {"aceptar": "Ciérrala con un resumen y guarda las lecciones que valgan.",
              "devolver": "Encarga la fase «corregir»: vuelve a quien la construyó."}[decision]
    return f"Veredicto anotado. {follow}"


def ask_user(project: str, page: Page, question: str) -> str:
    """La decisión se le anota al usuario como duda (sin interrumpirle) y la orden queda esperando. Es norma: la
    obra sigue con todo lo que no dependa de esa respuesta."""
    if not question.strip():
        raise OrderError("Escribe qué tiene que decidir el usuario y con qué opciones.")
    store = brain_index().store
    title = f"{page.title}: {question.strip().splitlines()[0][:90]}"
    try:
        doubt = doubts.add(store, _brain(project), title, f"Orden de trabajo {page.id}.\n\n{question.strip()}",
                           "La orden espera esta decisión; el resto de la obra sigue mientras tanto.")
    except BrainError as error:
        raise OrderError(str(error)) from error
    brain_index().fresh()
    _save(project, page, "esperando al usuario", entry=_entry("Decisión para el usuario", question), pending=doubt.id)
    return (f"Anotada para el usuario como {doubt.id}: le sale en Inicio, sin interrumpirle. Esta orden espera; sigue "
            "con lo que no dependa de esa respuesta. Cuando contesta, «ver» la orden te enseña la respuesta.")


def _open_doubt(project: str, pending: str) -> bool:
    if not pending:
        return False
    try:
        return brain_index().store.read(_brain(project), pending).status == doubts.OPEN
    except BrainError:
        return False


def _answer(project: str, page: Page) -> str:
    pending = state(project, page)["Pendiente"]
    if not pending:
        return ""
    try:
        doubt = brain_index().store.read(_brain(project), pending)
    except BrainError:
        return ""
    if doubt.status == doubts.OPEN:
        return f"\n\n(Esperando la respuesta del usuario: {pending}.)"
    marker = next((mark for mark in ("## Respuesta del usuario", "## Respuesta de Pablo") if mark in doubt.body), "")
    answer = doubt.body.split(marker, 1)[1].strip() if marker else "(respondida sin texto)"
    return (f"\n\nEl usuario ha contestado ({pending}): {answer}\nSigue la orden según su respuesta; anótala con "
            "«veredicto» (devolver, o aceptar si ya está revisada) para que quede en el historial.")


def close(project: str, order_id: str, summary: str) -> str:
    page = load(project, order_id)
    _require_review(project, page)
    phase = state(project, page)["Fase"]
    if phase not in ("cerrar", "cerrada") or not summary.strip():
        raise OrderError("El cierre exige aceptación con evidencia y un resumen.")
    if phase == "cerrada":
        return f"La orden {page.id} ya estaba cerrada; no se cuenta dos veces."
    _save(project, page, "cerrada", entry=_entry("Cerrada", summary), status="validada")
    for writer in names(project, page, "Escribieron"):
        crews.record_verified(writer, f"{_brain(project)}/{page.id}")
    return (f"Orden {page.id} cerrada y guardada en el cerebro del proyecto. Si dejó algo que valga para otra vez, "
            "guárdalo como lección (proc-aprender-de-cada-encargo).")


def _require_review(project: str, page: Page) -> None:
    writers = set(names(project, page, "Escribieron"))
    reviewers = set(names(project, page, "Revisaron")) - {"OpenCode"}
    if not writers or not reviewers or reviewers & writers:
        raise OrderError("No se acepta ni cierra sin la revisión de otra cuadrilla independiente "
                         "(o de AGRO si no escribió).")


def deliver(project: str, order_id: str, text: str) -> str:
    """AGRO entrega lo que ha construido o corregido él mismo. Lo siguiente es que lo revise otra cuadrilla."""
    page = load(project, order_id)
    if state(project, page)["Fase"] not in ("construir (AGRO)", "corregir (AGRO)"):
        raise OrderError("La orden no está esperando una entrega de AGRO.")
    if crews.LOCAL not in names(project, page, "Escribieron"):
        raise OrderError("Esta orden no la estás construyendo tú: entrega quien la tiene.")
    if not text.strip():
        raise OrderError("Di qué cambiaste (archivos) y cómo lo comprobaste (órdenes y resultado).")
    _save(project, page, "revisar", entry=_entry("Entrega de AGRO", text))
    return "Entregado. Ahora «revisar» con orden_encargar: lo revisará otra cuadrilla, nunca tú."


def show(project: str, order_id: str) -> str:
    page = load(project, order_id)
    return f"# {page.title} ({_brain(project)}/{page.id})\n{page.body}{_answer(project, page)}"
