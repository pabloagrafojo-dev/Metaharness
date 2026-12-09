"""Rutas de la voz. De momento, el texto para hablar: la interfaz lo lee con las voces de Windows mientras
llega el motor de voz local elegido en la prueba de escucha (P-003)."""
from __future__ import annotations

from typing import Any

from ..voice.speech_text import chunks


def speech(payload: dict[str, Any]) -> dict[str, Any]:
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Falta el texto.")
    return {"chunks": chunks(text)}


POST_ROUTES = {"/api/voice/speech": speech}
