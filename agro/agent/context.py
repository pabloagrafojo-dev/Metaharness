"""Ventana de contexto de una conversación: cuánto ocupa y cómo se compacta sin perder lo aprendido.

Cuando la conversación pasa del umbral, la parte antigua se resume con el propio modelo, el resumen sustituye
a esos mensajes y se guarda como página de sesión en el cerebro del proyecto (autoindexado, D-008)."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from ..brain.pages import new_page
from ..brain.service import brain_index, project_of
from ..engine import client
from ..engine import settings as engine_settings
from . import images
from .sessions import Session

CHARS_PER_TOKEN = 3.2     # estimación conservadora para español y código
COMPACT_AT = 0.7          # se compacta al 70 % de la ventana
KEEP_RECENT = 8           # mensajes recientes que se conservan tal cual
SUMMARY_TOKENS = 1500
FALLBACK_CHARS = 12_000    # extracto que se guarda si el modelo no consigue resumir
SUMMARY_MARK = "[Resumen de la conversación anterior]"
SUMMARY_ACK = "Entendido: sigo desde ese resumen."
TRANSCRIPT_SHARE = 0.5    # el texto que se resume no pasa de media ventana (el resto, para responder)
INSTRUCTIONS = (
    "Resume esta conversación de trabajo para poder continuarla sin el texto original. En español, con estas "
    "secciones: Objetivo, Hecho (con archivos y evidencia), Decidido, Pendiente, Datos que no se pueden perder. "
    "No inventes nada que no esté en la conversación."
)


def overhead_tokens(*parts: Any) -> int:
    """Lo que viaja en cada llamada además de los mensajes: instrucciones y esquemas de funciones."""
    size = sum(len(part) if isinstance(part, str) else len(json.dumps(part, ensure_ascii=False)) for part in parts)
    return int(size / CHARS_PER_TOKEN)


def estimate_tokens(messages: list[dict[str, Any]], overhead: int = 0) -> int:
    total = overhead
    for message in images.only_recent(messages):
        content = message.get("content")
        text = {**message, "content": images.text_of(content)} if isinstance(content, list) else message
        total += len(json.dumps(text, ensure_ascii=False)) / CHARS_PER_TOKEN
        total += images.image_count(content) * images.TOKENS_PER_IMAGE
    return int(total)


def usage(session: Session, overhead: int = 0) -> dict[str, int]:
    return {"used": estimate_tokens(session.messages, overhead), "limit": engine_settings.load().context}


def compact_if_needed(session: Session, project: str, overhead: int = 0, save: bool = True) -> bool:
    """Compacta si hace falta. Devuelve True si lo ha hecho. Con `save=False` (Solo lectura) el resumen se usa
    en la conversación pero no se escribe en el cerebro."""
    limit = engine_settings.load().context
    if estimate_tokens(session.messages, overhead) < limit * COMPACT_AT:
        return False
    cut = _cut_point(session.messages)
    if cut <= 0:
        return False
    old, recent = session.messages[:cut], session.messages[cut:]
    budget = int(limit * TRANSCRIPT_SHARE * CHARS_PER_TOKEN)
    summary = _summarize(old, budget)
    if save:
        _save_session_page(session, project, summary)
    head = [{"role": "user", "content": f"{SUMMARY_MARK}\n{summary}"}]
    if recent and recent[0]["role"] == "user":      # nunca dos mensajes del usuario seguidos
        head.append({"role": "assistant", "content": SUMMARY_ACK})
    session.messages = [*head, *recent]
    return True


def _summarize(old: list[dict[str, Any]], budget: int) -> str:
    """Resumen por el modelo. Un modelo que razona puede gastar el tope pensando y no devolver texto: se reintenta
    con más margen y, si tampoco, se guarda un extracto literal. Compactar nunca tumba el turno."""
    request = [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": _transcript(old, budget)}]
    for tokens in (SUMMARY_TOKENS, SUMMARY_TOKENS * 4):
        try:
            return client.complete(request, max_tokens=tokens)
        except client.EngineError:
            continue
    return ("(No se pudo resumir con el modelo; extracto literal del principio y del final.)\n"
            + _transcript(old, min(budget, FALLBACK_CHARS)))


def _cut_point(messages: list[dict[str, Any]]) -> int:
    """Dónde cortar sin separar una llamada de su resultado: el último mensaje antes de los recientes que no
    es un resultado de función, mejor si es del usuario. Así también se compacta un turno largo de un solo
    mensaje del usuario seguido de muchas funciones."""
    start = max(0, len(messages) - KEEP_RECENT)
    for wanted in ("user", "assistant"):
        for index in range(start, 0, -1):
            if messages[index]["role"] == wanted:
                return index
    return 0


def _transcript(messages: list[dict[str, Any]], budget: int | None = None) -> str:
    """El texto a resumir. Si no cabe, se queda el principio (el objetivo) y el final (lo último)."""
    lines = []
    for message in messages:
        content = images.text_of(message.get("content"))
        calls = ", ".join(call["function"]["name"] for call in message.get("tool_calls", []))
        lines.append(f"{message['role']}: {content[:4000]}" + (f" [usa: {calls}]" if calls else ""))
    text = "\n".join(lines)
    if budget and len(text) > budget:
        keep = budget // 2
        text = f"{text[:keep]}\n[… parte central omitida …]\n{text[-keep:]}"
    return text


def _save_session_page(session: Session, project: str, summary: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    page = new_page("sesion", f"Sesión {stamp} {session.id[:6]}", description="Resumen de una conversación de "
                    "trabajo al compactar su contexto.", body=summary, tags=["sesion", "autoindexado"])
    brain_index().store.save(project_of(project), page, author="asistente")
    brain_index().fresh()
