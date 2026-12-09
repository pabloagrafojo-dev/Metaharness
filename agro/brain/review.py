"""Revisión del cerebro: lo que una sesión de consolidación debe arreglar. Solo informa; no cambia nada."""
from __future__ import annotations

from itertools import combinations
from typing import Any

from . import embeddings
from .index import BrainIndex, key_of

LONG_PAGE_CHARS = 6000
DUPLICATE_SIMILARITY = 0.9


def review(index: BrainIndex) -> dict[str, Any]:
    index.fresh()
    with index.database() as db:
        pages = {row["key"]: row for row in db.execute("SELECT key, brain, id, title, type, body FROM pages")}
        links = [(row["source"], row["target"]) for row in db.execute("SELECT source, target FROM links")]
        vectors = {row["key"]: embeddings.from_bytes(row["vector"]) for row in db.execute("SELECT * FROM vectors")}
    linked = {source for source, _ in links} | {target for _, target in links if target in pages}
    broken = [{"page": source, "link": target} for source, target in links if target not in pages]
    orphans = [key for key, page in pages.items() if key not in linked and page["type"] != "sesion"]
    long_pages = [key for key, page in pages.items() if len(page["body"]) > LONG_PAGE_CHARS]
    duplicates = [{"a": first, "b": second, "similarity": round(score, 3)}
                  for first, second in combinations(sorted(vectors), 2)
                  if (score := embeddings.cosine(vectors[first], vectors[second])) >= DUPLICATE_SIMILARITY]
    pending = [key_of(brain, page.id) for brain, page in index.store.pending()]
    return {"pages": len(pages), "broken_links": broken, "orphans": sorted(orphans), "long_pages": sorted(long_pages),
            "possible_duplicates": duplicates, "pending_proposals": pending}
