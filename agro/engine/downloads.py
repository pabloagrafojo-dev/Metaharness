"""Descargas de modelos desde Hugging Face, hechas por AGRO en Windows: reanudables y con huella SHA-256.

Cada descarga va a %USERPROFILE%\\models\\<nombre> y deja su estado en memoria para la interfaz."""
from __future__ import annotations

import hashlib
import http.client
import json
import logging
import os
import re
import shutil
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HUB = "https://huggingface.co"
CHUNK = 4 * 1024 * 1024
TIMEOUT_S = 60
RETRIES = 30
MAX_BACKOFF_S = 30
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
RETRYABLE_HTTP = {408, 429, 500, 502, 503, 504}
log = logging.getLogger("agro.engine")


class DownloadError(ValueError):
    """La descarga no se puede empezar o ha fallado."""


@dataclass
class Download:
    id: str
    repo: str
    folder: str
    dest: str
    state: str = "preparando"          # preparando, descargando, verificando, lista, error
    detail: str = ""
    files: list[dict[str, Any]] = field(default_factory=list)   # nombre, tamaño, recibido, sha256

    @property
    def received(self) -> int:
        return sum(item["have"] for item in self.files)


_downloads: dict[str, Download] = {}
_lock = threading.Lock()


def models_home() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()) / "models"


def start(repo: str, folder: str, extra: tuple[str, ...] = (), dest_name: str = "") -> Download:
    """Empieza (o reanuda) la descarga de los .gguf de `folder` y de los archivos `extra` de la raíz."""
    _check_source(repo, folder)
    name = dest_name or f"{repo.split('/')[1].removesuffix('-GGUF')}-{folder.replace('/', '-')}"
    download = Download(id=name, repo=repo, folder=folder, dest=str(_destination(name)))
    with _lock:
        running = _downloads.get(name)
        if running and running.state in ("preparando", "descargando", "verificando"):
            return running
        _downloads[name] = download
    threading.Thread(target=_run, args=(download, extra), name=f"descarga-{name}", daemon=True).start()
    return download


def status() -> list[dict[str, Any]]:
    with _lock:
        return [{**asdict(item), "received": item.received, "total": sum(f["size"] for f in item.files)}
                for item in _downloads.values()]


def _run(download: Download, extra: tuple[str, ...]) -> None:
    try:
        listing = _list(download.repo, download.folder) + [item for item in _list(download.repo, "")
                                                           if item["path"] in extra]
        weights = [item for item in listing if item["path"].endswith(".gguf")]
        if not weights:
            raise DownloadError(f"No hay archivos .gguf en {download.repo}/{download.folder}.")
        download.files = [{"name": Path(item["path"]).name, "path": item["path"], "size": int(item["size"]),
                           "sha256": (item.get("lfs") or {}).get("oid", ""), "have": 0} for item in weights]
        Path(download.dest).mkdir(parents=True, exist_ok=True)
        _check_space(download)
        download.state = "descargando"
        for item in download.files:
            _fetch(download, item)
        download.state = "verificando"
        for item in download.files:
            _verify(download, item)
        download.state = "lista"
    except (DownloadError, OSError, ValueError) as error:
        download.state, download.detail = "error", str(error)
    except Exception as error:      # noqa: BLE001 - un hilo de descarga nunca se queda en «descargando»
        log.exception("Descarga %s rota", download.id)
        download.state, download.detail = "error", f"Error inesperado: {error}"


def _list(repo: str, folder: str) -> list[dict[str, Any]]:
    url = f"{HUB}/api/models/{repo}/tree/main" + (f"/{folder}" if folder else "")
    try:
        with urlopen(Request(url, headers={"User-Agent": "AGRO"}), timeout=TIMEOUT_S) as response:
            return [item for item in json.load(response) if item.get("type") == "file"]
    except (HTTPError, URLError, TimeoutError) as error:
        raise DownloadError(f"No se pudo leer la lista de archivos: {error}") from error


def _fetch(download: Download, item: dict[str, Any]) -> None:
    """Pide lo que falta. Solo añade al archivo si el servidor devuelve ese trozo (206); si manda el archivo
    entero (200), empieza de cero para no duplicar bytes."""
    target = Path(download.dest) / Path(item["name"]).name
    for attempt in range(RETRIES):
        item["have"] = target.stat().st_size if target.exists() else 0
        if item["have"] >= item["size"]:
            return
        request = Request(f"{HUB}/{download.repo}/resolve/main/{item['path']}",
                          headers={"User-Agent": "AGRO", "Range": f"bytes={item['have']}-"})
        try:
            with urlopen(request, timeout=TIMEOUT_S) as response:
                partial = response.status == 206
                if not partial:
                    item["have"] = 0
                with target.open("ab" if partial else "wb") as out:
                    while chunk := response.read(CHUNK):
                        out.write(chunk)
                        item["have"] += len(chunk)
        except HTTPError as error:
            if error.code not in RETRYABLE_HTTP:
                raise DownloadError(f"Hugging Face respondió {error.code} con {item['name']}.") from error
        except (URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            pass   # se reintenta desde lo ya recibido
        time.sleep(min(MAX_BACKOFF_S, 2 ** attempt))
    raise DownloadError(f"No se pudo completar {item['name']} tras {RETRIES} intentos.")


def _check_source(repo: str, folder: str) -> None:
    parts = [part for part in folder.split("/") if part] if folder else []
    if not REPO.fullmatch(repo) or ".." in repo or any(not NAME.fullmatch(part) or part == ".." for part in parts) \
            or folder.startswith("/"):
        raise DownloadError("Repositorio o carpeta no válidos.")


def _destination(name: str) -> Path:
    home = models_home().resolve()
    target = (home / name).resolve()
    if not NAME.fullmatch(name) or ".." in name or target.parent != home:
        raise DownloadError(f"Nombre de carpeta no válido: {name!r}")
    return target


def _check_space(download: Download) -> None:
    missing = sum(max(0, item["size"] - item["have"]) for item in download.files)
    free = shutil.disk_usage(download.dest).free
    if missing > free:
        raise DownloadError(f"Faltan {missing // 2**30} GB y solo hay {free // 2**30} GB libres en el disco.")


def _verify(download: Download, item: dict[str, Any]) -> None:
    if not item["sha256"]:
        return
    digest = hashlib.sha256()
    with (Path(download.dest) / Path(item["name"]).name).open("rb") as source:
        while chunk := source.read(CHUNK):
            digest.update(chunk)
    if digest.hexdigest() != item["sha256"]:
        raise DownloadError(f"Huella incorrecta en {item['name']}: bórralo y vuelve a descargar.")
