"""Cliente del motor local por su API compatible con OpenAI."""
from __future__ import annotations

import json
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from . import recipes, settings

STATUS_TIMEOUT_S = 3
# 8192 tokens a ~55 tok/s son 150 s, más la lectura de un contexto de 100K: 180 s se quedaba corto
COMPLETION_TIMEOUT_S = 600
RETRY_STATUS = {429, 500, 502, 503, 504}
RETRY_WAITS_S = (2, 6)          # dos reintentos; si el servidor pide más espera (Retry-After), hasta 30 s
MAX_RETRY_AFTER_S = 30


class EngineError(Exception):
    """El motor no responde o responde algo que no se puede usar."""


def request(path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Llama a la API compatible con OpenAI del motor (`/v1/...`)."""
    return call(f"{settings.local_endpoint()[0]}/{path}", payload)


def native(path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Llama a la API propia de llama-server (`/completion`, `/props`), que da tiempos y aciertos del borrador."""
    return call(f"{settings.local_endpoint()[0].removesuffix('/v1')}/{path}", payload)


def _principal(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Petición al modelo principal: el local o el proveedor por API que el usuario haya elegido."""
    from . import providers

    try:
        base, model, headers = providers.target()
    except providers.ProviderError as error:
        raise EngineError(str(error)) from error
    if headers:   # proveedor por API: su muestreo es cosa suya
        return call(f"{base}/{path}", {**payload, "model": model}, headers, f"el proveedor {providers.principal()}")
    sampling, _source = recipes.sampling_for(model)
    return call(f"{base}/{path}", {**sampling, **payload, "model": model}, headers, "el motor local")


def _where(url: str) -> str:
    """Máquina y puerto, nunca usuario ni contraseña que pudiera llevar la dirección."""
    parts = urlsplit(url)
    return f"{parts.hostname or '?'}{f':{parts.port}' if parts.port else ''}"


def _wait_for(error: HTTPError, attempt: int) -> float:
    try:
        asked = float(error.headers.get("Retry-After", "")) if error.headers else 0.0
    except ValueError:
        asked = 0.0
    return min(MAX_RETRY_AFTER_S, max(asked, RETRY_WAITS_S[attempt]))


def call(url: str, payload: dict[str, Any] | None, headers: dict[str, str] | None = None,
          who: str = "el motor local") -> dict[str, Any]:
    """Sin proxies del sistema: el motor local es una dirección local y las API van directas por https.
    Una petición de respuesta que choca con «demasiadas peticiones» (429) o un fallo pasajero del servidor
    (5xx) se reintenta dos veces, esperando lo que pida el servidor."""
    body = None if payload is None else json.dumps(payload).encode()
    timeout = COMPLETION_TIMEOUT_S if body else STATUS_TIMEOUT_S
    attempt = 0
    while True:
        request_ = Request(url, data=body, headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with build_opener(ProxyHandler({})).open(request_, timeout=timeout) as response:
                result = json.load(response)
            break
        except HTTPError as error:
            if body and error.code in RETRY_STATUS and attempt < len(RETRY_WAITS_S):
                time.sleep(_wait_for(error, attempt))
                attempt += 1
                continue
            detail = error.read(1000).decode(errors="replace")
            raise EngineError(f"{who} devolvió HTTP {error.code}: {detail}") from error
        except (URLError, TimeoutError, OSError, ValueError) as error:
            raise EngineError(f"No se pudo consultar {who} ({_where(url)}). {error}") from error
    if not isinstance(result, dict):
        raise EngineError(f"{who} respondió algo que no es un objeto JSON.")
    return result


def _first_choice(result: dict[str, Any]) -> dict[str, Any] | None:
    choices = result.get("choices")
    first = choices[0] if isinstance(choices, list) and choices else None
    return first if isinstance(first, dict) else None


def active_model() -> str:
    """Nombre del modelo configurado, si el motor lo está sirviendo."""
    wanted = settings.local_endpoint()[1]
    served = [item.get("id") for item in request("models").get("data", [])]
    if wanted not in served:
        raise EngineError(f"El motor no anuncia el modelo {wanted}.")
    return wanted


def complete(messages: list[dict[str, str]], max_tokens: int = 700) -> str:
    """Pide una respuesta de chat y devuelve su texto, con el muestreo de la receta del modelo."""
    first = _first_choice(_principal("chat/completions", {"messages": messages, "max_tokens": max_tokens}))
    message = first.get("message") if first else None
    reply = message.get("content") if isinstance(message, dict) else None
    if not isinstance(reply, str) or not reply.strip():
        raise EngineError("El motor no devolvió texto.")
    return reply


def chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
         max_tokens: int = 8192) -> dict[str, Any]:
    """Pide un turno de chat que puede incluir llamadas a funciones. Devuelve el mensaje del modelo.

    El tope cubre también el razonamiento de Qwen4, que cuenta como tokens de salida."""
    payload: dict[str, Any] = {"messages": messages, "max_tokens": max_tokens}
    if tools:
        payload["tools"] = tools
    first = _first_choice(_principal("chat/completions", payload))
    message = first.get("message") if first else None
    if not isinstance(message, dict):
        raise EngineError("El motor no devolvió un mensaje.")
    if first.get("finish_reason") == "length" and not message.get("content") and not message.get("tool_calls"):
        raise EngineError(f"El modelo agotó los {max_tokens} tokens pensando, sin llegar a responder.")
    return message
