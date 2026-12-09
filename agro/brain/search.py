"""Búsqueda híbrida: palabras exactas (FTS5) más parecido de significado (vectores), sumadas por rango."""
from __future__ import annotations

import heapq
import re
import sqlite3
from array import array
from dataclasses import dataclass

from . import embeddings
from .index import BrainIndex

RRF = 60          # constante de fusión por rango recíproco
CANDIDATES = 40


@dataclass(frozen=True)
class Hit:
    key: str
    brain: str
    id: str
    type: str
    title: str
    description: str
    score: float


def search(index: BrainIndex, query: str, brains: list[str] | None = None, limit: int = 8) -> list[Hit]:
    index.fresh()
    with index.database() as db:
        scope, params = _scope(brains)
        ranks: dict[str, float] = {}
        for position, key in enumerate(_by_words(db, query, scope, params)):
            ranks[key] = ranks.get(key, 0.0) + 1.0 / (RRF + position)
        for position, key in enumerate(_by_meaning(index.vectors(db), query, brains)):
            ranks[key] = ranks.get(key, 0.0) + 1.0 / (RRF + position)
        best = sorted(ranks, key=ranks.__getitem__, reverse=True)[:limit]
        rows = {row["key"]: row for row in db.execute(
            f"SELECT * FROM pages WHERE key IN ({','.join('?' * len(best))})", best)} if best else {}
    return [Hit(key, rows[key]["brain"], rows[key]["id"], rows[key]["type"], rows[key]["title"],
                rows[key]["description"], round(ranks[key], 5)) for key in best if key in rows]


def _scope(brains: list[str] | None) -> tuple[str, list[str]]:
    if not brains:
        return "", []
    return f" AND p.brain IN ({','.join('?' * len(brains))})", list(brains)


def _by_words(db: sqlite3.Connection, query: str, scope: str, params: list[str]) -> list[str]:
    words = re.findall(r"\w+", query)
    if not words:
        return []
    match = " OR ".join(f'"{word}"' for word in words)
    rows = db.execute(
        "SELECT f.key FROM pages_fts f JOIN pages p ON p.key = f.key "
        f"WHERE pages_fts MATCH ?{scope} ORDER BY bm25(pages_fts, 0, 5, 2, 1) LIMIT ?",
        [match, *params, CANDIDATES])
    return [row["key"] for row in rows]


def _by_meaning(vectors: dict[str, array], query: str, brains: list[str] | None) -> list[str]:
    """Contra los vectores en memoria (no se leen ni se deserializan de SQLite en cada búsqueda)."""
    target = embeddings.sparse(embeddings.embed(query))
    if not target:
        return []
    wanted = set(brains or [])
    scored = [(embeddings.sparse_cosine(target, vector), key) for key, vector in vectors.items()
              if not wanted or key.rsplit("/", 1)[0] in wanted]
    return [key for score, key in heapq.nlargest(CANDIDATES, scored) if score > 0.08]
