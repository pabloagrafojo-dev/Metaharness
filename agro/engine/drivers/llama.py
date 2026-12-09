"""llama-server de llama.cpp: orden de arranque con el reparto de memoria calculado."""
from __future__ import annotations

from pathlib import Path

from ..settings import EngineSettings

KV_CACHE_TYPE = "q8_0"
BATCH = 2048


def command(settings: EngineSettings, expert_cache_mib: int | None, log: Path) -> list[str]:
    """Tronco y contexto en la GPU; tabla n-gram en disco; visión en CPU. Los expertos van enteros a la GPU
    si caben (`expert_cache_mib` None) o se quedan en RAM con una caché en la GPU del tamaño indicado."""
    arguments = [settings.server, "-m", settings.model]
    if settings.vision:
        arguments += ["--mmproj", settings.vision, "--no-mmproj-offload"]
    arguments += [
        "--alias", settings.alias, "--host", "127.0.0.1", "--port", str(settings.port),
        "-ngl", "99", *_experts(expert_cache_mib, settings.moe_cpu_share), "-fit", "off",
        "--load-mode", "mmap", "--lazy-mode", "on", "-ot", "per_layer_token_embd=CPU",
        "-c", str(settings.context), "-np", "1", "-ctk", KV_CACHE_TYPE, "-ctv", KV_CACHE_TYPE, "-fa", "on",
        "-b", str(max(BATCH, settings.ubatch)), "-ub", str(settings.ubatch),
        "-t", str(settings.threads), "-tb", str(settings.threads),
        "--jinja", "--temp", "1.0", "--top-p", "0.95", "--top-k", "20", "--min-p", "0.0",
        "--log-file", str(log),
    ]
    if settings.cpu_mask:
        arguments += ["-C", settings.cpu_mask, "--cpu-strict", "1"]
    if settings.mtp:
        arguments += ["--spec-type", "draft-mtp"]
        if settings.mtp_tokens:
            arguments += ["--spec-draft-n-max", str(settings.mtp_tokens)]
    return arguments


def _experts(cache_mib: int | None, cpu_share: float) -> list[str]:
    """Con caché, los fallos se suben a la GPU; con `cpu_share`, esa parte la calcula la CPU desde la RAM, que
    con un modelo grande (Q8) sale más rápido que esperar al bus."""
    if cache_mib is None:
        return []
    share = ["--moe-cache-cpu-share", f"{cpu_share:g}"] if cpu_share > 0 else []
    return ["--cpu-moe", "--moe-cache-mib", str(cache_mib), *share]
