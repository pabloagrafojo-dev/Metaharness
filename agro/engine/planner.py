"""Reparto de la VRAM: cuánta caché de expertos cabe dejando una reserva libre."""
from __future__ import annotations

from .catalog import Model

CACHE_STEP_MIB = 256
MIN_CACHE_MIB = 2048
DEFAULT_RESERVE_MIB = 1024
# Medido con Qwen4 y caché KV q8_0: 2259 MiB de contexto y cálculo para 147456 tokens.
CONTEXT_MIB_PER_1K_TOKENS = 16
FIRST_START_MARGIN_MIB = 600
# La capa MTP y su contexto de borrador, hasta tener la medida real del primer arranque.
MTP_FIRST_START_MIB = 1024
# Cálculo por encima del lote de 1024 tokens. Medido con Qwen4 Q8 el 2026-12-09: 2048 → +911, 4096 → +1781,
# 8192 → +3700 MiB; 0.6 MiB por token cubre los tres por arriba.
BASE_UBATCH = 1024
UBATCH_MIB_PER_TOKEN = 0.6


class PlanError(ValueError):
    """No hay VRAM suficiente para el reparto pedido."""


def first_start_cost_mib(model: Model, context_tokens: int, mtp: bool = False, ubatch: int = BASE_UBATCH) -> int:
    """Coste fijo estimado de VRAM antes de tener una medición real del arranque."""
    context = context_tokens * CONTEXT_MIB_PER_1K_TOKENS // 1000
    batch = round(max(0, ubatch - BASE_UBATCH) * UBATCH_MIB_PER_TOKEN)
    return model.trunk_mib + context + batch + FIRST_START_MARGIN_MIB + (MTP_FIRST_START_MIB if mtp else 0)


def fits_in_gpu(model: Model, context_tokens: int, free_vram_mib: int, reserve_mib: int = DEFAULT_RESERVE_MIB,
                mtp: bool = False, ubatch: int = BASE_UBATCH) -> bool:
    """¿Caben tronco y expertos enteros en la GPU dejando la reserva? Entonces no hace falta repartir."""
    whole = first_start_cost_mib(model, context_tokens, mtp, ubatch) + model.experts_mib
    return whole <= free_vram_mib - reserve_mib


def expert_cache_mib(free_vram_mib: int, fixed_cost_mib: int, reserve_mib: int = DEFAULT_RESERVE_MIB) -> int:
    """Caché de expertos que deja libre la reserva, redondeada hacia abajo."""
    room = free_vram_mib - reserve_mib - fixed_cost_mib
    cache = room // CACHE_STEP_MIB * CACHE_STEP_MIB
    if cache < MIN_CACHE_MIB:
        raise PlanError("No queda VRAM para la caché de expertos: otro programa está usando la GPU.")
    return cache
