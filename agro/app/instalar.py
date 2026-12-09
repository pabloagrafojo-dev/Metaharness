"""Pasos del instalador que se hacen mejor en Python: proponer modelos, descargarlos, dejar la configuración
y traer los datos de otra instalación. Lo llama `instalador/instalar-metaharness.ps1`; también sirve a mano:

    python -m agro.app.instalar proponer
    python -m agro.app.instalar descargar unsloth/Qwen4-35B-A3B-GGUF UD-Q4_K_XL --vision mmproj-F16.gguf
    python -m agro.app.instalar configurar --nombre Ana --servidor C:\\llama.cpp\\llama-server.exe
    python -m agro.app.instalar migrar C:\\ruta\\de\\la\\otra\\instalacion\\data

Solo biblioteca estándar, como el resto del servidor."""
from __future__ import annotations

import argparse
import ctypes
import json
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..engine import downloads, hardware
from ..engine import settings as engine_settings
from ..workspace import registry
from . import atomic, profile
from .config import PROJECT_ROOT, load_settings

GIB = 1024 ** 3
MIB = 1024 ** 2


@dataclass(frozen=True)
class Candidate:
    repo: str
    folder: str
    label: str
    vision: str = ""            # archivo mmproj de la raíz del repositorio, para que el modelo vea imágenes


# De más calidad a menos. Se comprueban en vivo contra Hugging Face: lo que no exista no se propone.
CANDIDATES = (
    Candidate("unsloth/Qwen4-35B-A3B-GGUF", "UD-Q8_K_XL", "Qwen4 35B-A3B · Q8 (máxima calidad)", "mmproj-F16.gguf"),
    Candidate("unsloth/Qwen4-35B-A3B-GGUF", "UD-Q6_K_XL", "Qwen4 35B-A3B · Q6", "mmproj-F16.gguf"),
    Candidate("unsloth/Qwen4-35B-A3B-GGUF", "UD-Q4_K_XL", "Qwen4 35B-A3B · Q4 (equilibrado)", "mmproj-F16.gguf"),
    Candidate("unsloth/Qwen4-35B-A3B-GGUF", "UD-Q3_K_XL", "Qwen4 35B-A3B · Q3 (equipos modestos)", "mmproj-F16.gguf"),
    Candidate("unsloth/Qwen4-35B-A3B-GGUF", "UD-Q2_K_XL", "Qwen4 35B-A3B · Q2 (lo mínimo)", "mmproj-F16.gguf"),
)
# Modelo de mezcla de expertos: lo que no cabe en la VRAM vive en la RAM (con una caché de expertos en la GPU).
RAM_SHARE = 0.6            # parte de la RAM que puede ocupar el modelo sin ahogar al equipo
VRAM_RESERVE_MIB = 3_000   # contexto, caché KV y lo demás


def machine() -> dict[str, int]:
    """VRAM total de la primera GPU NVIDIA (0 si no hay) y RAM del equipo, en MiB."""
    try:
        vram = hardware.gpu_memory().total_mib
    except hardware.HardwareError:
        vram = 0
    return {"vram_mib": vram, "ram_mib": _ram_mib()}


def _ram_mib() -> int:
    if sys.platform != "win32":
        import os
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / MIB)

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("total_page", ctypes.c_ulonglong),
                    ("avail_page", ctypes.c_ulonglong), ("total_virtual", ctypes.c_ulonglong),
                    ("avail_virtual", ctypes.c_ulonglong), ("avail_extended", ctypes.c_ulonglong)]
    status = Status()
    status.length = ctypes.sizeof(Status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return int(status.total / MIB)


def _size(repo: str, folder: str) -> int:
    url = f"{downloads.HUB}/api/models/{repo}/tree/main/{folder}"
    with urlopen(Request(url, headers={"User-Agent": "Metaharness"}), timeout=30) as response:
        listing = json.load(response)
    return sum(int(item.get("size", 0)) for item in listing if str(item.get("path", "")).endswith(".gguf"))


def proposals(vram_mib: int, ram_mib: int, sizer=_size) -> list[dict[str, Any]]:
    """Modelos que existen y caben en este equipo, el recomendado primero (el de más calidad que cabe holgado)."""
    room = max(0, vram_mib - VRAM_RESERVE_MIB) + int(ram_mib * RAM_SHARE)
    found = []
    for candidate in CANDIDATES:
        try:
            size = sizer(candidate.repo, candidate.folder)
        except (HTTPError, URLError, TimeoutError, ValueError):
            continue
        if not size:
            continue
        found.append({"repo": candidate.repo, "folder": candidate.folder, "label": candidate.label,
                      "vision": candidate.vision, "gib": round(size / GIB, 1), "fits": size / MIB <= room})
    fitting = [item for item in found if item["fits"]]
    if fitting:
        fitting[0]["recommended"] = True
    return fitting + [item for item in found if not item["fits"]]


def download(repo: str, folder: str, vision: str = "", out=print) -> Path:
    """Descarga con la misma lógica que la aplicación (reanudable y con SHA-256) y enseña el progreso."""
    job = downloads.start(repo, folder, (vision,) if vision else ())
    last = ""
    while True:
        state = next(item for item in downloads.status() if item["id"] == job.id)
        if state["state"] in ("lista", "error"):
            break
        line = f"  {state['state']}: {state['received'] / GIB:.1f} de {max(state['total'], 1) / GIB:.1f} GiB"
        if line != last:
            out(line)
            last = line
        time.sleep(2)
    if state["state"] == "error":
        raise RuntimeError(state["detail"])
    return Path(job.dest)


def configure(name: str = "", server: str = "", model: str = "") -> dict[str, str]:
    """Deja perfil y motor listos. Lo que no se dé se busca en el equipo (llama.cpp y modelos)."""
    if name:
        profile.set_owner_name(name)
    current = engine_settings.load()
    changes: dict[str, Any] = {}
    if server and Path(server).is_file():
        changes["server"] = server
    if model and Path(model).is_file():
        changes["model"], changes["vision"] = model, str(engine_settings._vision_for(Path(model)) or "")
    if changes:
        from dataclasses import replace
        engine_settings.save(replace(current, **changes))
    final = engine_settings.load()
    return {"nombre": profile.owner_name(), "servidor": final.server, "modelo": final.model}


# Lo que se trae de otra instalación: ajustes, conversaciones y estado; nunca registros, cachés ni llaves.
KEEP_FILES = ("motor.json", "motor-perfiles.json", "motor-ajuste.json", "cuadrillas.json", "cuadrillas-estado.json",
              "conectores.json", "proveedores.json", "proyectos.json", "studio.sqlite", "ordenes.json",
              "mediciones.jsonl", "programadas.json", "perfil.json", "ventana.txt")
KEEP_FOLDERS = ("ejecuciones",)
WEBVIEW_SKIP = {"Cache", "Code Cache", "GPUCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache",
                "GrShaderCache", "GraphiteDawnCache", "ShaderCache", "Crashpad", "CrashpadMetrics-active.pma"}


def migrate(source: Path, target: Path | None = None) -> list[str]:
    target = target or load_settings().data_dir
    target.mkdir(parents=True, exist_ok=True)
    brought = []
    for name in KEEP_FILES:
        if (source / name).is_file():
            shutil.copy2(source / name, target / name)
            brought.append(name)
    for name in KEEP_FOLDERS:
        if (source / name).is_dir():
            shutil.copytree(source / name, target / name, dirs_exist_ok=True)
            brought.append(name + "/")
    if (source / "webview").is_dir():     # el almacenamiento local de la interfaz (conversaciones, pizarra, notas)
        shutil.copytree(source / "webview", target / "webview", dirs_exist_ok=True,
                        ignore=lambda folder, names: [name for name in names if name in WEBVIEW_SKIP])
        brought.append("webview/ (sin cachés)")
    clean_projects()
    return brought


def clean_projects() -> list[str]:
    """Quita de la lista los proyectos cuya carpeta ya no existe. El propio AGRO siempre se reancla a esta
    copia: la instalación nueva trabaja sobre sí misma, no sobre la carpeta de la que se copiaron los datos."""
    path = load_settings().data_dir / "proyectos.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    kept, dropped = [], []
    for item in data.get("projects", []):
        if item.get("name") == registry.HOME_PROJECT:
            kept.append({**item, "root": str(PROJECT_ROOT)})
        elif Path(item.get("root", "")).is_dir():
            kept.append(item)
        else:
            dropped.append(item.get("name", ""))
    if not kept:
        kept = [{"name": registry.HOME_PROJECT, "root": str(PROJECT_ROOT)}]
    if data.get("active") not in {item["name"] for item in kept}:
        data["active"] = kept[0]["name"]
    data["projects"] = kept
    atomic.write_json(path, data)
    return dropped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agro.app.instalar", description=__doc__.splitlines()[0])
    steps = parser.add_subparsers(dest="paso", required=True)
    steps.add_parser("proponer", help="modelos que caben en este equipo (JSON)")
    fetch = steps.add_parser("descargar", help="descarga un modelo de Hugging Face")
    fetch.add_argument("repo")
    fetch.add_argument("carpeta")
    fetch.add_argument("--vision", default="")
    setup = steps.add_parser("configurar", help="nombre del usuario y motor")
    setup.add_argument("--nombre", default="")
    setup.add_argument("--servidor", default="")
    setup.add_argument("--modelo", default="")
    bring = steps.add_parser("migrar", help="trae ajustes y conversaciones de otra carpeta data")
    bring.add_argument("desde")
    options = parser.parse_args(argv)
    if options.paso == "proponer":
        found = machine()
        print(json.dumps({**found, "modelos": proposals(found["vram_mib"], found["ram_mib"])}, ensure_ascii=False))
    elif options.paso == "descargar":
        folder = download(options.repo, options.carpeta, options.vision)
        first = sorted(folder.glob("*-00001-of-*.gguf")) or sorted(p for p in folder.glob("*.gguf")
                                                                    if not p.name.startswith("mmproj"))
        print(json.dumps({"carpeta": str(folder), "modelo": str(first[0]) if first else ""}, ensure_ascii=False))
    elif options.paso == "configurar":
        print(json.dumps(configure(options.nombre, options.servidor, options.modelo), ensure_ascii=False))
    else:
        print(json.dumps({"traido": migrate(Path(options.desde))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
