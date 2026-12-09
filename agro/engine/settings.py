"""Configuración del motor local: qué servidor, qué modelo y con qué reparto. Se guarda en data/motor.json."""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from ..app import atomic
from ..app.config import load_settings

FILE_NAME = "motor.json"
DEFAULT_ALIAS = "qwen4-35b-a3b"
DEFAULT_PORT = 8080
DEFAULT_CONTEXT = 147_456     # 144K tokens (D-013)
DEFAULT_RESERVE_MIB = 1024    # VRAM que queda libre (D-013)
# En la caché de Hugging Face solo se miran las instantáneas: recorrerla entera tarda segundos.
SHARD_SUFFIX = re.compile(r"-\d{5}-of-\d{5}$")
MODEL_PATTERNS = ("UD-Q8_K_XL/*-00001-of-*.gguf", "*/*-00001-of-*.gguf", "*.gguf", "*/*.gguf")


@dataclass(frozen=True)
class EngineSettings:
    server: str          # llama-server.exe
    model: str           # primer fragmento GGUF
    vision: str          # mmproj, o vacío
    alias: str = DEFAULT_ALIAS
    port: int = DEFAULT_PORT
    context: int = DEFAULT_CONTEXT
    reserve_mib: int = DEFAULT_RESERVE_MIB
    threads: int = 8
    mtp: bool = False    # predicción de varios tokens con la capa MTP del propio modelo
    mtp_tokens: int = 0  # tokens que adelanta MTP en cada paso; 0 deja el valor de llama.cpp
    ubatch: int = 1024   # tokens por lote físico: más lee más rápido, pero gasta VRAM que deja de ser caché
    moe_cpu_share: float = 0.0   # parte de los fallos de la caché de expertos que calcula la CPU (0 a 1)
    cpu_mask: str = ""   # núcleos para los hilos (hexadecimal, p. ej. 0xFFFF = los 16 primeros núcleos)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"


def local_endpoint() -> tuple[str, str]:
    """Dirección y nombre del modelo local: los de motor.json (puerto y alias que se usan al arrancarlo).
    AGRO_ENGINE_URL y AGRO_ENGINE_MODEL mandan si existen (pruebas, o un motor servido por otro programa)."""
    url, model = os.environ.get("AGRO_ENGINE_URL"), os.environ.get("AGRO_ENGINE_MODEL")
    if url and model:
        return url.rstrip("/"), model
    configured = load()
    return (url or configured.url).rstrip("/"), model or configured.alias


def load() -> EngineSettings:
    """La configuración guardada. La primera vez se deduce del equipo y se guarda."""
    path = _file()
    if not path.is_file():
        found = discover()
        save(found)
        return found
    saved = json.loads(path.read_text(encoding="utf-8"))
    known = {key: value for key, value in saved.items() if key in EngineSettings.__annotations__}
    settings = replace(EngineSettings(server="", model="", vision=""), **known)
    missing = [field for field in ("server", "model") if not Path(getattr(settings, field) or "\0").is_file()]
    if missing:     # carpeta copiada de otro PC (o programa movido): se busca otra vez en este equipo
        found = discover()
        fixes = {field: getattr(found, field) for field in missing if Path(getattr(found, field) or "\0").is_file()}
        if "model" in fixes:
            fixes["vision"] = found.vision
        if fixes:
            settings = replace(settings, **fixes)
            save(settings)
    return settings


PROFILES_FILE = "motor-perfiles.json"
PROFILE_FIELDS = ("context", "ubatch", "moe_cpu_share", "threads", "cpu_mask", "mtp", "mtp_tokens")


def _key(model: str) -> str:
    """La misma ruta de Windows escrita con otras mayúsculas o barras es el mismo modelo."""
    return os.path.normcase(os.path.normpath(model)) if model else ""


def profile_for(model: str) -> dict:
    """Ajustes de reparto de un modelo en este PC (data/motor-perfiles.json): los medidos o los últimos que se
    usaron con él. Sin perfil, los valores por defecto: un modelo nunca hereda los ajustes de otro."""
    profiles = {_key(name): entry for name, entry in _profiles().items()}
    saved = profiles.get(_key(model)) or _profiles().get(Path(model).name) or {}
    defaults = asdict(EngineSettings(server="", model="", vision=""))
    return {key: saved.get(key, defaults[key]) for key in PROFILE_FIELDS}


def remember_profile(settings: EngineSettings) -> None:
    """Guarda los ajustes de reparto del modelo actual antes de cambiar a otro, para recuperarlos al volver."""
    profiles = {_key(name): entry for name, entry in _profiles().items()}
    entry = profiles.get(_key(settings.model), {})
    entry.update({key: getattr(settings, key) for key in PROFILE_FIELDS})
    profiles[_key(settings.model)] = entry
    path = load_settings().data_dir / PROFILES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, profiles)


def _profiles() -> dict:
    try:
        saved = json.loads((load_settings().data_dir / PROFILES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def save(settings: EngineSettings) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path, asdict(settings), indent=2)


def discover(home: Path | None = None) -> EngineSettings:
    """llama.cpp en ~/llama.cpp y el modelo en ~/models o en la caché de Hugging Face (D-013, D-017)."""
    home = home or Path(os.environ.get("USERPROFILE") or Path.home())
    server = home / "llama.cpp" / ("llama-server.exe" if os.name == "nt" else "llama-server")
    model = _first_model(home)
    vision = _vision_for(model) if model else None
    return EngineSettings(server=str(server), model=str(model or ""), vision=str(vision or ""))


def available_models(home: Path | None = None) -> list[dict[str, str]]:
    """Modelos GGUF instalados, en ~/models y en la caché de Hugging Face. Uno por modelo (su primer fragmento)."""
    home = home or Path(os.environ.get("USERPROFILE") or Path.home())
    found: dict[str, dict[str, str]] = {}
    for folder in _model_folders(home):
        for path in sorted(folder.glob("*.gguf")) + sorted(folder.glob("*/*.gguf")):
            if not _is_model(path):
                continue
            vision = _vision_for(path)
            found[str(path)] = {"path": str(path), "name": SHARD_SUFFIX.sub("", path.stem),
                                "folder": str(path.parent), "vision": str(vision or "")}
    return sorted(found.values(), key=lambda item: item["name"].lower())


def _is_model(path: Path) -> bool:
    """Pesos de un modelo: ni visión, ni MTP suelto, ni imatrix, ni fragmentos que no sean el primero."""
    if path.name.startswith(("mmproj", "mtp", "imatrix")):
        return False
    return "-of-" not in path.name or "-00001-of-" in path.name


def _model_folders(home: Path) -> list[Path]:
    hub = home / ".cache" / "huggingface" / "hub"
    return [folder for folder in [home / "models", *sorted(hub.glob("models--*/snapshots/*"))] if folder.is_dir()]


def _first_model(home: Path) -> Path | None:
    hub = home / ".cache" / "huggingface" / "hub"
    folders = [home / "models", *sorted(hub.glob("models--*/snapshots/*"))]
    for pattern in MODEL_PATTERNS:
        for folder in folders:
            if not folder.is_dir():
                continue
            weights = (path for path in folder.glob(pattern) if not path.name.startswith(("mmproj", "mtp")))
            found = sorted(weights, key=lambda path: path.stat().st_mtime, reverse=True)
            if found:
                return found[0]
    return None


def _vision_for(model: Path) -> Path | None:
    """El mmproj suele estar en la carpeta del modelo o en la de encima (caso de Hugging Face)."""
    for folder in (model.parent, model.parent.parent):
        candidates = sorted(folder.glob("mmproj*.gguf"))
        if candidates:
            return candidates[0]
    return None


def _file() -> Path:
    return load_settings().data_dir / FILE_NAME
