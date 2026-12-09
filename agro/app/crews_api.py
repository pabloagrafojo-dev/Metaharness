"""Rutas de cuadrillas: qué hay instalado, si es compatible y qué ha autorizado el usuario."""
from __future__ import annotations

from typing import Any

from ..harnesses import crews


def listing(query: dict[str, str]) -> dict[str, Any]:
    return {"crews": crews.overview()}


def names(query: dict[str, str]) -> dict[str, Any]:
    """Solo los nombres (para elegir quién hace un paso), sin comprobar instalaciones."""
    return {"names": list(crews.CREWS)}


def authorize(payload: dict[str, Any]) -> dict[str, Any]:
    allowed = payload.get("allowed")
    if not isinstance(allowed, bool):
        raise ValueError("Falta si se autoriza o no.")
    crews.set_authorized(str(payload.get("name", "")), allowed)
    return listing({})


GET_ROUTES = {"api/crews": listing, "api/crews/names": names}
POST_ROUTES = {"/api/crews/authorize": authorize}
