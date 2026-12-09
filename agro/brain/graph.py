"""Grafo del cerebro para la interfaz: nodos (páginas) y relaciones (enlaces), tal como están en disco."""
from __future__ import annotations

from datetime import datetime

from .index import BrainIndex
from .pages import TYPES


def graph(index: BrainIndex, brains: list[str] | None = None) -> dict[str, object]:
    index.fresh()
    with index.database() as db:
        where = f" WHERE brain IN ({','.join('?' * len(brains))})" if brains else ""
        rows = db.execute("SELECT key, brain, id, type, title, description, status, uses, mtime FROM pages" + where,
                          list(brains or [])).fetchall()
        nodes = [{"key": row["key"], "brain": row["brain"], "id": row["id"], "type": row["type"],
                  "typeName": TYPES[row["type"]][1] if row["type"] in TYPES else row["type"], "title": row["title"],
                  "description": row["description"], "status": row["status"], "uses": row["uses"],
                  "updated": datetime.fromtimestamp(row["mtime"]).isoformat(timespec="minutes") if row["mtime"] else ""}
                 for row in rows]
        known = {node["key"] for node in nodes}
        edges = [[row["source"], row["target"]] for row in db.execute("SELECT source, target FROM links")
                 if row["source"] in known and row["target"] in known]
    return {"nodes": nodes, "edges": edges}
