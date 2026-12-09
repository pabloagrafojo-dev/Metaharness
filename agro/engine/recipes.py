"""Recetas de muestreo por familia de modelo, con su fuente (R1.9). Solo se aplican al motor local: los
proveedores por API ponen las suyas y algunos rechazan parámetros como `top_k`."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Recipe:
    family: str
    pattern: str
    sampling: dict[str, float]
    source: str


RECIPES = (
    # Modo con razonamiento, el predeterminado de Qwen4 (ficha del modelo y receta de vLLM, diciembre de 2026).
    Recipe("Qwen4", r"qwen-?4", {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "presence_penalty": 0.0},
           "https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B"),
)
FALLBACK = {"temperature": 0.7}


def sampling_for(model: str) -> tuple[dict[str, float], str]:
    """Parámetros de muestreo para un modelo y de dónde salen."""
    for recipe in RECIPES:
        if re.search(recipe.pattern, model, re.IGNORECASE):
            return dict(recipe.sampling), recipe.source
    return dict(FALLBACK), ""
