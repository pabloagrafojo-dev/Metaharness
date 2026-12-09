"""Semilla del cerebro: las páginas con las que nace.

Cada página se instala una vez. Si la semilla mejora en una versión nueva de AGRO, la página se actualiza
solo si nadie la ha tocado desde que se instaló; si el usuario (o AGRO) la cambió o la borró, se respeta."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..app import atomic
from .pages import parse, render
from .store import GLOBAL, BrainStore

SEED = Path(__file__).with_name("seed")
LEDGER = "_semilla.json"
USER_OWNED = "del-usuario"   # en el registro: la página existía antes que la semilla
SEED_AUTHOR = "semilla"


def install(store: BrainStore, project_brain: str) -> list[str]:
    """Instala las páginas nuevas de la semilla y pone al día las que siguen intactas. Devuelve las claves
    instaladas o actualizadas."""
    ledger = _load_ledger(store)
    changed = []
    for folder, brain in (("global", GLOBAL), ("proyecto", project_brain)):
        for source in sorted((SEED / folder).rglob("*.md")):
            page = parse(source.read_text(encoding="utf-8"))
            key, path = f"{brain}/{page.id}", store.path_of(brain, page)
            wanted = render(page)
            if key not in ledger:
                if path.exists():           # ya había una página del usuario con ese id: es suya, no se toca
                    ledger[key] = USER_OWNED
                    continue
                store.write(brain, page, page.author)
                changed.append(key)
                ledger[key] = _digest(path.read_text(encoding="utf-8"))
                continue
            if not path.exists():
                continue    # el usuario la borró: no vuelve
            current = path.read_text(encoding="utf-8")
            if current != wanted and _untouched(current, ledger[key]):
                store.write(brain, page, page.author)
                ledger[key] = _digest(wanted)
                changed.append(key)
    store.root.mkdir(parents=True, exist_ok=True)
    atomic.write_json(store.root / LEDGER, ledger, sort_keys=True)
    return changed


def _untouched(current: str, installed_digest: str | None) -> bool:
    if installed_digest in (USER_OWNED, "de-pablo"):     # «de-pablo»: registros de antes del nombre configurable
        return False
    if installed_digest is None:    # registro antiguo sin huella: vale si sigue firmada por la semilla
        return parse(current).author == SEED_AUTHOR
    return _digest(current) == installed_digest


def _load_ledger(store: BrainStore) -> dict[str, str | None]:
    path = store.root / LEDGER
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {key: None for key in data} if isinstance(data, list) else data


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
