"""Actividad y crecimiento del cerebro, leídos del registro (`registro.jsonl`) y de las páginas."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from typing import Any

from .pages import TYPES
from .store import BrainStore

DAYS = 14
RECENT = 40
ACTIONS = {"escribe": "escribió", "propone": "propuso", "acepta": "aceptó", "rechaza": "rechazó"}


def activity(store: BrainStore, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    entries = _entries(store)
    first_day = today - timedelta(days=DAYS - 1)
    per_day = Counter(entry["at"][:10] for entry in entries if entry["at"][:10] >= first_day.isoformat())
    growth = [{"day": (first_day + timedelta(days=offset)).isoformat(),
               "changes": per_day.get((first_day + timedelta(days=offset)).isoformat(), 0)} for offset in range(DAYS)]
    types = Counter(page.type for brain in store.brains() for _, page in store.pages(brain))
    return {"growth": growth,
            "types": [{"type": kind, "name": TYPES[kind][1], "pages": count} for kind, count in types.most_common()],
            "authors": dict(Counter(entry.get("autor", "") for entry in entries).most_common()),
            "recent": [{**entry, "verb": ACTIONS.get(entry.get("accion", ""), entry.get("accion", ""))}
                       for entry in entries[-RECENT:][::-1]]}


def _entries(store: BrainStore) -> list[dict[str, Any]]:
    path = store.root / "registro.jsonl"
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("at"), str):
            found.append(entry)
    return found
