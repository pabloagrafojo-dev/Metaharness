"""Prueba fija de velocidad del motor: siempre las mismas peticiones, para comparar configuraciones.

Mide tokens por segundo al escribir (generación) y al leer (procesado del prompt) con los tiempos que da
el propio llama-server, y la VRAM libre. Cada resultado se añade a data/mediciones.jsonl."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from statistics import mean
from typing import Any

from ..app.config import load_settings
from . import client, hardware, settings

GENERATE_TOKENS = 384
SEED = 7
CASES = {
    "codigo": "Escribe en Python una clase LRUCache con get y put en O(1), con docstrings y tres pruebas con pytest.",
    "prosa": "Explica en español, en unos seis párrafos, cómo funciona una caché de expertos en un modelo MoE "
             "que reparte sus pesos entre la VRAM y la RAM, y qué la hace rápida o lenta.",
    "razonamiento": "Un tren sale a las 9:40 a 84 km/h y otro a las 10:10 a 112 km/h por la misma vía y en el mismo "
                    "sentido. ¿A qué hora y a qué distancia alcanza el segundo al primero? Razona paso a paso.",
}
LOG_LINE = "[{hour:02d}:{minute:02d}] servicio-{service}: petición {number} atendida en {ms} ms"
LONG_READ = "Resume en tres frases el siguiente registro.\n" + "\n".join(
    LOG_LINE.format(hour=hour, minute=minute, service=hour % 7, number=hour * 60 + minute, ms=(hour * minute) % 97)
    for hour in range(24) for minute in range(0, 60, 2))


def run() -> dict[str, Any]:
    """Ejecuta la prueba contra el motor que está sirviendo ahora y guarda el resultado."""
    config = settings.load()
    cases = {name: _complete(prompt, GENERATE_TOKENS) for name, prompt in CASES.items()}
    reading = _complete(LONG_READ, 64)
    drafted = sum(case.get("draft_n", 0) for case in cases.values())
    accepted = sum(case.get("draft_n_accepted", 0) for case in cases.values())
    result = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": config.alias, "context": config.context, "mtp": config.mtp, "mtp_tokens": config.mtp_tokens,
        "ubatch": config.ubatch, "moe_cpu_share": config.moe_cpu_share, "threads": config.threads,
        "write_tok_s": round(mean(case["predicted_per_second"] for case in cases.values()), 1),
        "write_by_case": {name: round(case["predicted_per_second"], 1) for name, case in cases.items()},
        "read_tok_s": round(reading["prompt_per_second"], 1), "read_tokens": reading["prompt_n"],
        "draft_acceptance": round(accepted / drafted, 3) if drafted else None,
        "free_vram_mib": _free_vram(),
    }
    path = load_settings().data_dir / "mediciones.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as results:
        results.write(json.dumps(result, ensure_ascii=False) + "\n")
    return result


def history(limit: int = 20) -> list[dict[str, Any]]:
    path = load_settings().data_dir / "mediciones.jsonl"
    if not path.is_file():
        return []
    found = []
    for line in reversed(path.read_text(encoding="utf-8").splitlines()[-limit:]):
        try:
            found.append(json.loads(line))
        except ValueError:
            continue   # una línea cortada (corte de luz) no tumba la lista
    return found


def _complete(prompt: str, tokens: int) -> dict[str, Any]:
    answer = client.native("completion", {"prompt": prompt, "n_predict": tokens, "seed": SEED,
                                          "cache_prompt": False, "ignore_eos": True})
    timings = answer.get("timings")
    if not isinstance(timings, dict) or "predicted_per_second" not in timings:
        raise client.EngineError("El motor no devolvió tiempos de la prueba.")
    return timings


def _free_vram() -> int | None:
    try:
        return hardware.gpu_memory().free_mib
    except hardware.HardwareError:
        return None
