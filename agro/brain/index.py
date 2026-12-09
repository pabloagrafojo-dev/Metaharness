"""Índice del cerebro en SQLite: palabras (FTS5), vectores y enlaces. Se puede borrar y se reconstruye."""
from __future__ import annotations

import sqlite3
import threading
import time
from array import array
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from . import embeddings
from .pages import Page, PageError, parse
from .store import BrainStore

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages(key TEXT PRIMARY KEY, brain TEXT, id TEXT, type TEXT, title TEXT,
    description TEXT, status TEXT, path TEXT, mtime REAL, uses INTEGER DEFAULT 0, body TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(key UNINDEXED, title, description, body,
    tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS links(source TEXT, target TEXT);
CREATE TABLE IF NOT EXISTS vectors(key TEXT PRIMARY KEY, vector BLOB);
CREATE INDEX IF NOT EXISTS idx_pages_brain ON pages(brain);
CREATE INDEX IF NOT EXISTS idx_pages_path ON pages(path);
CREATE INDEX IF NOT EXISTS idx_links_source ON links(source);
CREATE INDEX IF NOT EXISTS idx_links_target ON links(target);
"""
FRESH_S = 20        # cada cuánto se vuelve a mirar el disco entero (cambios hechos por otros programas)


def key_of(brain: str, page_id: str) -> str:
    return f"{brain}/{page_id}"


class BrainIndex:
    def __init__(self, store: BrainStore) -> None:
        self.store = store
        self.path = store.root / "_indice" / "cerebro.sqlite"
        self._lock = threading.RLock()
        self._prepared = False
        self._synced_at = 0.0
        self._vectors: dict[str, array] | None = None      # caché de vectores en memoria, por clave

    @contextmanager
    def database(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            if not self._prepared or not self.path.exists():
                with self._lock:
                    db.execute("PRAGMA journal_mode=WAL")     # lectores y escritor a la vez sin bloquearse
                    db.executescript(SCHEMA)
                    self._prepared = True
            db.execute("PRAGMA synchronous=NORMAL")
            with db:
                yield db

    def fresh(self) -> int:
        """Al día con lo que cambió AGRO (páginas apuntadas por el almacén) y, cada FRESH_S segundos, con el disco
        entero. Es lo que usan búsquedas, grafo y escrituras; `sync` mira siempre todo."""
        with self._lock:
            if time.monotonic() - self._synced_at > FRESH_S:
                return self.sync()
            changed = self.store.take_changed()
        if not changed:
            return 0
        with self.database() as db:
            for brain, path in changed:
                self._refresh(db, brain, path)
        return len(changed)

    def _refresh(self, db: sqlite3.Connection, brain: str, path: Path) -> None:
        row = db.execute("SELECT key FROM pages WHERE path = ?", (str(path),)).fetchone()
        if not path.is_file():
            if row:
                self._remove(db, row["key"])
            return
        try:
            page = parse(path.read_text(encoding="utf-8"))
        except PageError:
            return
        self._upsert(db, brain, key_of(brain, page.id), path, path.stat().st_mtime, page)

    def sync(self) -> int:
        """Pone el índice al día con los archivos: añade, actualiza y quita. Devuelve cuántas páginas cambió."""
        changed = 0
        with self._lock:
            self.store.take_changed()
            self._synced_at = time.monotonic()
        with self.database() as db:
            rows = db.execute("SELECT key, path, mtime FROM pages")
            known = {row["path"]: (row["key"], row["mtime"]) for row in rows}
            seen = set()
            for brain in self.store.brains():
                for path in self.store.page_paths(brain):
                    mtime = path.stat().st_mtime
                    indexed = known.get(str(path))
                    if indexed and indexed[1] == mtime:    # sin cambios: no hace falta ni leerla
                        seen.add(indexed[0])
                        continue
                    try:
                        page = parse(path.read_text(encoding="utf-8"))
                    except PageError:
                        continue
                    key = key_of(brain, page.id)
                    seen.add(key)
                    self._upsert(db, brain, key, path, mtime, page)
                    changed += 1
            for key in {key for key, _ in known.values()} - seen:
                self._remove(db, key)
                changed += 1
        return changed

    def rebuild(self) -> int:
        with self._lock:
            for suffix in ("", "-wal", "-shm"):
                Path(f"{self.path}{suffix}").unlink(missing_ok=True)
            self._prepared, self._vectors = False, None
        return self.sync()

    def vectors(self, db: sqlite3.Connection) -> dict[str, array]:
        """Todos los vectores, leídos de SQLite una vez y mantenidos al día con cada alta y baja."""
        with self._lock:
            if self._vectors is None:
                self._vectors = {row["key"]: embeddings.from_bytes(row["vector"])
                                 for row in db.execute("SELECT key, vector FROM vectors")}
            return self._vectors

    def count_use(self, keys: list[str]) -> None:
        with self.database() as db:
            db.executemany("UPDATE pages SET uses = uses + 1 WHERE key = ?", [(key,) for key in keys])

    def _upsert(self, db: sqlite3.Connection, brain: str, key: str, path: Path, mtime: float, page: Page) -> None:
        previous = db.execute("SELECT uses FROM pages WHERE key = ?", (key,)).fetchone()
        self._remove(db, key)
        db.execute("INSERT INTO pages(key,brain,id,type,title,description,status,path,mtime,uses,body) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?,?)",     # las veces que se ha usado no vuelven a cero al editarla
                   (key, brain, page.id, page.type, page.title, page.description, page.status, str(path), mtime,
                    previous["uses"] if previous else 0, page.body))
        db.execute("INSERT INTO pages_fts(key,title,description,body) VALUES(?,?,?,?)",
                   (key, page.title, page.description, page.body))
        db.executemany("INSERT INTO links(source,target) VALUES(?,?)",
                       [(key, _link_key(brain, link)) for link in page.links])
        vector = embeddings.embed(f"{page.title}\n{page.title}\n{page.description}\n{page.body[:3000]}")
        db.execute("INSERT INTO vectors(key,vector) VALUES(?,?)", (key, embeddings.to_bytes(vector)))
        with self._lock:
            if self._vectors is not None:
                self._vectors[key] = vector

    def _remove(self, db: sqlite3.Connection, key: str) -> None:
        for table in ("pages", "pages_fts", "vectors"):
            db.execute(f"DELETE FROM {table} WHERE key = ?", (key,))
        db.execute("DELETE FROM links WHERE source = ?", (key,))
        with self._lock:
            if self._vectors is not None:
                self._vectors.pop(key, None)


def _link_key(brain: str, link: str) -> str:
    """Un enlace es `id` (mismo cerebro), `global/id` o `proyectos/<nombre>/id`."""
    if link.startswith(("global/", "proyectos/")):
        return link
    return key_of(brain, link)
