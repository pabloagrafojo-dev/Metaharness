"""Ciclo de vida del motor local: reutiliza uno que ya responda, arranca uno propio y lo apaga al salir."""
from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path

from ..app import atomic, processes
from ..app.config import load_settings
from . import client, hardware, job, planner, settings
from .catalog import CatalogError, describe_model
from .drivers import llama

START_TIMEOUT_S = 240
POLL_S = 1.0
TUNING_FILE = "motor-ajuste.json"
STATUS_TTL_S = 2.0
VRAM_TTL_S = 8.0
log = logging.getLogger("agro.engine")


class EngineState(str, Enum):
    OFF = "apagado"
    STARTING = "arrancando"
    READY = "listo"
    EXTERNAL = "externo"      # otro programa (por ejemplo Hermes) ya lo sirve
    FAILED = "error"


@dataclass
class EngineStatus:
    state: EngineState
    detail: str = ""
    model: str = ""
    expert_cache_mib: int = 0
    free_vram_mib: int | None = None
    whole_gpu: bool = False      # expertos enteros en la GPU, sin reparto con la RAM

    def as_dict(self) -> dict:
        return {**asdict(self), "state": self.state.value}


class EngineManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()             # solo cambios de estado; start() lo tiene al llamar a _observed()
        self._observe_lock = threading.Lock()      # una sola observación a la vez
        self._process: subprocess.Popen | None = None
        self._status = EngineStatus(EngineState.OFF)
        self._measured = True
        self._cached: EngineStatus | None = None
        self._cached_at = 0.0

    def status(self) -> EngineStatus:
        """Lo que hay ahora. La interfaz pregunta a menudo: la respuesta vale STATUS_TTL_S segundos."""
        with self._observe_lock:
            if self._cached is not None and time.monotonic() - self._cached_at < STATUS_TTL_S:
                return self._cached
            with self._lock:
                current = self._status
            if current.state is not EngineState.FAILED:
                observed = self._observed()          # sin el candado: puede tardar (HTTP, nvidia-smi)
                with self._lock:
                    if self._status is current:      # nadie lo cambió mientras se miraba
                        self._status = observed
                    current = self._status
            self._cached, self._cached_at = current, time.monotonic()
            return current

    def _forget_cached(self) -> None:
        self._cached = None

    def ensure_ready(self, timeout_s: float = START_TIMEOUT_S) -> EngineStatus:
        """Devuelve cuando el motor responde. Lo arranca si hace falta."""
        self.start()
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            current = self.status()
            if current.state in (EngineState.READY, EngineState.EXTERNAL):
                return current
            if current.state is EngineState.FAILED:
                raise client.EngineError(current.detail)
            time.sleep(POLL_S)
        self.stop()      # un llama-server que no llegó a responder no se queda ocupando la VRAM
        raise client.EngineError("El motor no respondió a tiempo y se ha parado. Revisa data/motor.log.")

    def start(self) -> EngineStatus:
        self._forget_cached()
        with self._lock:
            if self._status.state is EngineState.STARTING:
                return self._status
            observed = self._observed()
            if observed.state in (EngineState.READY, EngineState.EXTERNAL):
                self._status = observed
                return observed
            try:
                self._status = self._launch()
            except (OSError, ValueError, CatalogError, hardware.HardwareError, planner.PlanError) as error:
                log.error("El motor no pudo arrancar: %s", error)
                self._status = EngineStatus(EngineState.FAILED, str(error))
            return self._status

    def stop(self) -> None:
        """Apaga solo el motor que arrancó AGRO; nunca uno ajeno."""
        with self._lock:
            process, self._process = self._process, None
            self._status = EngineStatus(EngineState.OFF)
        self._forget_cached()
        if process and process.poll() is None:      # la espera, fuera del candado: el estado ya dice apagado
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()

    def _observed(self) -> EngineStatus:
        """Lo que hay de verdad ahora: un motor propio vivo, uno ajeno que responde, o nada."""
        config = settings.load()
        with self._lock:
            process = self._process
            own = process is not None and process.poll() is None
            if process is not None and not own:
                detail = f"El motor se cerró (código {process.returncode}). Revisa data/motor.log."
                self._process = None
                return EngineStatus(EngineState.FAILED, detail)
        try:
            served = client.active_model()
        except client.EngineError:
            if own:   # vivo pero sin responder: sigue cargando, o un momento ocupado (se conserva su estado)
                return self._status if self._status.state in (EngineState.STARTING, EngineState.READY) \
                    else EngineStatus(EngineState.STARTING)
            return EngineStatus(EngineState.OFF, "", Path(config.model).name)
        state = EngineState.READY if own else EngineState.EXTERNAL
        if own and self._status.state is EngineState.STARTING and not self._measured:
            self._measured = True          # una vez por arranque, y solo con el reparto que se usó
            self._record_fixed_cost(config)
        return EngineStatus(state, "", served, self._status.expert_cache_mib, _free_vram(), self._status.whole_gpu)

    def _launch(self) -> EngineStatus:
        config = settings.load()
        for path, what in ((config.server, "llama-server"), (config.model, "el modelo")):
            if not path or not Path(path).is_file():
                raise ValueError(f"No encuentro {what}: {path or 'sin configurar'}. Revísalo en Ajustes > Motor.")
        model = describe_model(Path(config.model))
        free = hardware.gpu_memory().free_mib
        if planner.fits_in_gpu(model, config.context, free, config.reserve_mib, config.mtp, config.ubatch):
            cache = None
            log.info("Arrancando el motor: %s entero en la GPU", model.name)
        else:
            cost = self._fixed_cost(config) or planner.first_start_cost_mib(model, config.context, config.mtp,
                                                                            config.ubatch)
            cache = planner.expert_cache_mib(free, cost, config.reserve_mib)
            log.info("Arrancando el motor: %s con %s MiB de caché de expertos", model.name, cache)
        engine_log = load_settings().data_dir / "motor.log"
        arguments = llama.command(config, cache, engine_log)
        self._process = processes.start(arguments, cwd=Path(config.server).parent)
        job.bind_to_this_process(self._process.pid)
        self._free_before, self._measured = free, False
        return EngineStatus(EngineState.STARTING, "", model.name, cache or 0, free, whole_gpu=cache is None)

    def _fixed_cost(self, config: settings.EngineSettings) -> int | None:
        tuning = _tuning_file()
        if not tuning.is_file():
            return None
        saved = json.loads(tuning.read_text(encoding="utf-8"))
        entry = saved.get(_tuning_key(config), {})
        return int(entry["fixed_cost_mib"]) if "fixed_cost_mib" in entry else None

    def _record_fixed_cost(self, config: settings.EngineSettings) -> None:
        """Mide lo que ocupa el motor además de la caché, para afinar el reparto del siguiente arranque."""
        after = _free_vram(max_age_s=0)
        if after is None or self._status.whole_gpu:     # entero en la GPU no hay caché que descontar
            return
        cost = self._free_before - after - (self._status.expert_cache_mib or 0)
        if cost <= 0:
            return
        tuning = _tuning_file()
        saved = json.loads(tuning.read_text(encoding="utf-8")) if tuning.is_file() else {}
        saved = {key: value for key, value in saved.items() if isinstance(value, dict)}   # formato antiguo fuera
        saved[_tuning_key(config)] = {"fixed_cost_mib": cost, "free_after_mib": after}
        atomic.write_json(tuning, saved)
        log.info("Motor listo. Coste fijo medido: %s MiB; VRAM libre: %s MiB", cost, after)


_vram: tuple[float, int | None] = (0.0, None)


def _free_vram(max_age_s: float = VRAM_TTL_S) -> int | None:
    """VRAM libre; nvidia-smi tarda, así que el dato vale unos segundos."""
    global _vram
    if time.monotonic() - _vram[0] < max_age_s:
        return _vram[1]
    try:
        free = hardware.gpu_memory().free_mib
    except hardware.HardwareError:
        free = None
    _vram = (time.monotonic(), free)
    return free


def _tuning_key(config: settings.EngineSettings) -> str:
    """Cada combinación de modelo, contexto, MTP y lote ocupa distinto: se mide por separado. El lote de 1024
    conserva la clave antigua, así no se pierden las medidas ya hechas."""
    batch = "" if config.ubatch == planner.BASE_UBATCH else f"|lote-{config.ubatch}"
    return f"{config.model}|{config.context}|{'mtp' if config.mtp else 'sin-mtp'}{batch}"


def _tuning_file() -> Path:
    return load_settings().data_dir / TUNING_FILE


ENGINE = EngineManager()


def prepare_principal() -> None:
    """Con el modelo local como principal, lo arranca si hace falta; con un proveedor por API, nada."""
    from . import providers

    if providers.principal() == providers.LOCAL:
        ENGINE.ensure_ready()
