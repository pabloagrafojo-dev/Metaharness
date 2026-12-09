"""Reparto de VRAM, comprobado contra el arranque real del 2026-12-08."""
from pathlib import Path

import pytest

from agro.engine.catalog import Model
from agro.engine.planner import PlanError, expert_cache_mib, first_start_cost_mib

QWEN4_Q8 = Model("Qwen4-35B-A3B", "qwen4exp", (Path("m.gguf"),), 4466, 34176, 20752, 41)


def test_cache_matches_the_measured_start() -> None:
    assert expert_cache_mib(free_vram_mib=22612, fixed_cost_mib=6725) == 14848


def test_first_start_estimate_is_above_the_measured_cost() -> None:
    assert first_start_cost_mib(QWEN4_Q8, context_tokens=147456) == 4466 + 2359 + 600


def test_busy_gpu_is_reported() -> None:
    with pytest.raises(PlanError):
        expert_cache_mib(free_vram_mib=8000, fixed_cost_mib=6725)


def test_bigger_reading_batches_are_counted_before_the_first_start() -> None:
    """Medido el 2026-12-09 con Q8: lote 4096 a 104K ocupó 7816 MiB fijos. La estimación no puede quedarse corta."""
    estimate = first_start_cost_mib(QWEN4_Q8, context_tokens=106496, ubatch=4096)
    assert estimate >= 7816 and estimate - 7816 < 1024
