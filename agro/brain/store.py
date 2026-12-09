"""Archivos del cerebro: la verdad son los Markdown de la carpeta común; el índice se reconstruye desde ellos.

cerebro/
  global/<tipo>/<id>.md            lo que vale para todo
  proyectos/<proyecto>/<tipo>/<id>.md
  _propuestas/<cerebro>/<id>.md    pendientes de revisión del usuario
  _versiones/<cerebro>/<id>/...    versiones anteriores
  _originales/                     fuentes tal como entraron
  registro.jsonl                   quién escribió qué y cuándo
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .pages import PAGE_ID, TYPES, Page, PageError, parse, render

GLOBAL = "global"
PROPOSALS = "_propuestas"
VERSIONS = "_versiones"
ORIGINALS = "_originales"
# Entran como propuesta salvo que las escriba el usuario. La ficha de un agente decide el reparto: también.
OWNER = "usuario"                      # autor de lo que escribe el dueño desde la interfaz
OWNER_AUTHORS = {OWNER, "pablo"}       # «pablo»: el nombre que se usaba antes de hacerlo configurable
REVIEW_TYPES = {"decision", "preferencia", "agente"}
# «global» o «proyectos/<nombre>»: un solo tramo de carpeta, sin separadores, sin . o .., sin acabar en punto o
# espacio (Windows los quita y dos nombres serían la misma carpeta) ni nombres de dispositivo (con, nul, com1…).
BRAIN_NAME = re.compile(r"global|proyectos/(?!\.{1,2}$)(?!(?i:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?$)"
                        r"[^/\\:*?\"<>|\x00-\x1f]{0,119}[^/\\:*?\"<>|\x00-\x1f. ]")
log = logging.getLogger("agro.brain")


class BrainError(ValueError):
    """Operación no válida sobre el cerebro."""


def default_root() -> Path:
    """Carpeta común de memoria (D-014)."""
    configured = os.environ.get("AGRO_BRAIN")
    return Path(configured) if configured else Path(os.environ.get("USERPROFILE") or Path.home()) / "AGRO" / "cerebro"


def project_brain(name: str) -> str:
    return f"proyectos/{name}"


class BrainStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or default_root()
        self._changed: set[tuple[str, Path]] = set()    # páginas escritas desde la última puesta al día del índice
        self._changed_lock = threading.Lock()

    def mark_changed(self, brain: str, path: Path) -> None:
        with self._changed_lock:
            self._changed.add((brain, path))

    def take_changed(self) -> set[tuple[str, Path]]:
        with self._changed_lock:
            changed, self._changed = self._changed, set()
        return changed

    def brains(self) -> list[str]:
        found = [GLOBAL] if (self.root / GLOBAL).is_dir() else []
        projects = self.root / "proyectos"
        found += [project_brain(folder.name) for folder in sorted(projects.iterdir()) if folder.is_dir()] \
            if projects.is_dir() else []
        return found

    def path_of(self, brain: str, page: Page) -> Path:
        return self._brain_dir(brain) / page.folder / f"{page.id}.md"

    def page_paths(self, brain: str) -> list[Path]:
        folder = self._brain_dir(brain)
        return [path for type_folder, *_ in TYPES.values() for path in sorted((folder / type_folder).glob("*.md"))]

    def pages(self, brain: str) -> list[tuple[Path, Page]]:
        found = []
        for path in self.page_paths(brain):
            try:
                found.append((path, parse(path.read_text(encoding="utf-8"))))
            except PageError:
                continue   # una página mal formada no tumba el cerebro; la limpieza la señala
        return found

    def read(self, brain: str, page_id: str) -> Page:
        """Directo por ruta: cada página vive en <cerebro>/<carpeta de su tipo>/<id>.md y el prefijo del id dice
        el tipo. Si el prefijo no casa (páginas antiguas), se miran las demás carpetas, sin leer nada más."""
        if not PAGE_ID.fullmatch(page_id):
            raise BrainError(f"No existe la página {page_id} en {brain}.")
        folder = self._brain_dir(brain)
        prefix = page_id.split("-", 1)[0]
        folders = [type_folder for type_folder, _name, type_prefix in TYPES.values() if type_prefix == prefix]
        folders += [type_folder for type_folder, *_ in TYPES.values() if type_folder not in folders]
        for type_folder in folders:
            path = folder / type_folder / f"{page_id}.md"
            if not path.is_file():
                continue
            try:
                page = parse(path.read_text(encoding="utf-8"))
            except PageError as error:
                raise BrainError(f"La página {page_id} de {brain} está dañada: {error}") from error
            if page.id == page_id:
                return page
        raise BrainError(f"No existe la página {page_id} en {brain}.")

    def write(self, brain: str, page: Page, author: str) -> Path:
        """Guarda la página validada. La versión anterior se conserva."""
        path = self.path_of(brain, page)
        if path.is_file():
            self._keep_version(brain, page.id, path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(replace(page, author=author)), encoding="utf-8")
        self.mark_changed(brain, path)
        self.log("escribe", brain, page.id, author)
        return path

    def save(self, brain: str, page: Page, author: str) -> tuple[str, Path]:
        """Escribe directo o como propuesta según el tipo y el autor. Devuelve ("validada"|"propuesta", ruta)."""
        if page.type in REVIEW_TYPES and author not in OWNER_AUTHORS:
            return "propuesta", self.propose(brain, page, author)
        return "validada", self.write(brain, replace(page, status="validada"), author)

    def propose(self, brain: str, page: Page, author: str) -> Path:
        path = self._proposal_path(brain, page.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(replace(page, status="propuesta", author=author)), encoding="utf-8")
        self.log("propone", brain, page.id, author)
        return path

    def pending(self) -> list[tuple[str, Page]]:
        folder = self.root / PROPOSALS
        found = []
        for path in sorted(folder.rglob("*.md")) if folder.is_dir() else []:
            brain = path.parent.relative_to(folder).as_posix()
            try:
                found.append((brain, parse(path.read_text(encoding="utf-8"))))
            except (PageError, OSError) as error:   # una propuesta rota no tapa las demás
                log.warning("Propuesta ilegible %s: %s", path, error)
        return found

    def resolve(self, brain: str, page_id: str, accept: bool, author: str = OWNER) -> Page | None:
        path = self._proposal_path(brain, page_id)
        if not path.is_file():
            raise BrainError(f"No hay ninguna propuesta {page_id} en {brain}.")
        page = parse(path.read_text(encoding="utf-8"))
        if page.id != page_id:
            raise BrainError(f"La propuesta {page_id} contiene otra página ({page.id}).")
        if accept:      # primero se escribe; la propuesta solo se borra si la página quedó guardada
            self.write(brain, replace(page, status="validada"), page.author or author)
        path.unlink()
        self.log("acepta" if accept else "rechaza", brain, page_id, author)
        return page if accept else None

    def keep_original(self, source: Path) -> Path:
        folder = (self.root / ORIGINALS).resolve()
        target = folder / source.name
        if target.is_symlink() or not target.resolve().is_relative_to(folder):
            raise BrainError(f"No se guarda el original {source.name}: el destino sale de la carpeta de originales.")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
        return target

    def log(self, action: str, brain: str, page_id: str, author: str) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "accion": action,
                 "cerebro": brain, "pagina": page_id, "autor": author}
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / "registro.jsonl").open("a", encoding="utf-8") as registry:
            registry.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _keep_version(self, brain: str, page_id: str, path: Path) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        target = self.root / VERSIONS / brain / page_id / f"{stamp}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)

    def _brain_dir(self, brain: str) -> Path:
        _check_brain(brain)
        root = self.root.resolve()
        folder = (self.root / brain).resolve()
        if folder != root / GLOBAL and folder.parent != root / "proyectos":
            raise BrainError(f"Cerebro fuera de la carpeta común: {brain}")
        return folder

    def _proposal_path(self, brain: str, page_id: str) -> Path:
        _check_brain(brain)
        if not PAGE_ID.fullmatch(page_id):
            raise BrainError(f"Identificador de página no válido: {page_id!r}")
        proposals = (self.root / PROPOSALS).resolve()
        path = (proposals / brain / f"{page_id}.md").resolve()
        if not path.is_relative_to(proposals):
            raise BrainError(f"Propuesta fuera de la carpeta de propuestas: {brain}/{page_id}")
        return path


def _check_brain(brain: str) -> None:
    if not BRAIN_NAME.fullmatch(brain):
        raise BrainError(f"Cerebro desconocido: {brain!r}")
