"""Avisos para el usuario: todo lo que espera su decisión, junto, para la campana de la barra superior."""
from __future__ import annotations

from typing import Any

from ..brain import doubts
from ..brain.pages import TYPES
from ..brain.service import brain_index, scope
from ..flows import runner
from ..workspace.project import current_workspace

ATTENTION = {"esperando": "espera tu decisión", "interrumpida": "quedó interrumpida", "fallida": "falló"}


def notices(query: dict[str, str]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for run in runner.recent(limit=30):
        if run["status"] in ATTENTION and (run.get("waiting") or {}).get("type") not in ("espera", "subflujo"):
            items.append({"kind": "maquina", "text": f"La máquina «{run['name']}» {ATTENTION[run['status']]}",
                          "detail": run["project"], "project": run["project"], "flow": run["flow"],
                          "run": run["id"], "at": run["started"]})
    store = brain_index().store
    for brain, page in doubts.pending(store, scope(current_workspace().name, "todo")):
        items.append({"kind": "duda", "text": f"Duda de AGRO: {page.title}", "detail": brain, "at": page.created})
    for brain, page in store.pending():
        items.append({"kind": "propuesta", "text": f"Propuesta para el cerebro: {page.title}",
                      "detail": f"{TYPES[page.type][1]} · {brain}", "at": page.created})
    return {"notices": items}


GET_ROUTES = {"api/notices": notices}
