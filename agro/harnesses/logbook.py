"""Registro de obra: lo que se va haciendo en el proyecto, día a día, en su cerebro. Es norma, no opción.

Una página por día (`sesion-registro-de-obra-AAAA-MM-DD`) con una línea por hecho: encargos y su resultado,
fases y veredictos de las órdenes, decisiones que se le piden al usuario. Se añade al final del archivo sin
reescribirlo, para que un registro largo no guarde una copia entera por cada línea."""
from __future__ import annotations

import logging
import threading
from datetime import datetime

from ..brain.pages import LINE_BREAKS, new_page, render
from ..brain.service import brain_index, project_of
from ..policy.audit import mask_secrets

log = logging.getLogger("agro.registro")
_lock = threading.Lock()
LINE_LIMIT = 400


def page_id(day: str) -> str:
    return f"sesion-registro-de-obra-{day}"


def note(project: str | None, text: str) -> None:
    """Apunta una línea en el registro del proyecto (None: el activo). Si no se puede, lo dice en el registro
    del servidor y el trabajo sigue."""
    now = datetime.now()
    day = now.strftime("%Y-%m-%d")
    line = f"- {now.strftime('%H:%M')} · {mask_secrets(LINE_BREAKS.sub(' ', text).strip())[:LINE_LIMIT]}\n"
    try:
        if project is None:
            from ..workspace.project import current_workspace
            project = current_workspace().name
        with _lock:
            store = brain_index().store
            brain = project_of(project)
            page = new_page("sesion", f"Registro de obra {day}", description=f"Qué se hizo en el proyecto el {day}: "
                            "encargos, órdenes, veredictos y decisiones pendientes.", tags=["registro"])
            path = store.path_of(brain, page)
            if path.is_file():
                with path.open("a", encoding="utf-8") as handle:
                    handle.write(line)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(render(page).rstrip("\n") + "\n" + line, encoding="utf-8")
                store.log("escribe", brain, page.id, "agro")
            store.mark_changed(brain, path)
        brain_index().fresh()
    except Exception:    # el registro nunca para la obra
        log.exception("No se pudo apuntar en el registro de obra")
