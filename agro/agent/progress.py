"""Lo que AGRO está haciendo ahora mismo en cada conversación, para enseñarlo mientras trabaja.

Vive en memoria: la interfaz lo consulta cada poco mientras espera la respuesta. Al terminar el turno se borra."""
from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.Lock()
_live: dict[str, dict[str, Any]] = {}


def thinking(session_id: str) -> None:
    with _lock:
        current = _live.setdefault(session_id, {"steps": [], "since": time.time()})
        current.update(state="pensando", tool="", target="")


def working(session_id: str, tool: str, target: str) -> None:
    with _lock:
        current = _live.setdefault(session_id, {"steps": [], "since": time.time()})
        current.update(state="funcion", tool=tool, target=target)


def done_step(session_id: str, step: dict[str, str]) -> None:
    with _lock:
        _live.setdefault(session_id, {"steps": [], "since": time.time()})["steps"].append(step)


THOUGHT_LIMIT = 4_000     # lo que se enseña del razonamiento de cada paso
MAX_THOUGHTS = 60


def thought(session_id: str, reasoning: str, said: str = "") -> None:
    """Lo que el modelo pensó y dijo en el último paso, para el desplegable de la interfaz."""
    if not (reasoning.strip() or said.strip()):
        return
    with _lock:
        current = _live.setdefault(session_id, {"steps": [], "since": time.time()})
        thoughts = current.setdefault("thoughts", [])
        thoughts.append({"at": int(time.time() - current["since"]), "reasoning": reasoning.strip()[-THOUGHT_LIMIT:],
                         "said": said.strip()[:THOUGHT_LIMIT]})
        del thoughts[:-MAX_THOUGHTS]


def note(session_id: str, text: str) -> None:
    """Un mensaje del usuario que espera al siguiente paso."""
    with _lock:
        current = _live.setdefault(session_id, {"steps": [], "since": time.time()})
        current.setdefault("notes", []).append(text[:500])


def finish(session_id: str) -> None:
    with _lock:
        _live.pop(session_id, None)


def read(session_id: str) -> dict[str, Any]:
    with _lock:
        current = _live.get(session_id)
        if current is None:
            return {"state": "libre", "steps": [], "seconds": 0}
        return {**current, "steps": list(current["steps"]), "thoughts": list(current.get("thoughts", [])),
                "notes": list(current.get("notes", [])), "seconds": int(time.time() - current["since"])}
