"""Memoria disponible en la GPU y en el equipo."""
from __future__ import annotations

import ctypes
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ..app import processes

MIB = 1024 ** 2
QUERY_TIMEOUT_S = 10


class HardwareError(RuntimeError):
    """No se pudo medir la memoria del equipo."""


@dataclass(frozen=True)
class GpuMemory:
    total_mib: int
    free_mib: int


def gpu_memory(index: int = 0) -> GpuMemory:
    command = ["nvidia-smi", "-i", str(index), "--query-gpu=memory.total,memory.free",
               "--format=csv,noheader,nounits"]
    try:
        done = processes.run(command, capture_output=True, text=True, timeout=QUERY_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as error:
        raise HardwareError("No se pudo consultar la GPU con nvidia-smi.") from error
    if done.returncode != 0:
        raise HardwareError("No se pudo consultar la GPU con nvidia-smi.")
    return parse_gpu_memory(done.stdout)


def parse_gpu_memory(output: str) -> GpuMemory:
    try:
        total, free = (int(part) for part in output.strip().splitlines()[0].split(","))
    except (ValueError, IndexError) as error:
        raise HardwareError(f"Salida inesperada de nvidia-smi: {output!r}") from error
    return GpuMemory(total, free)


def available_ram_mib() -> int:
    if sys.platform == "win32":
        return _windows_available_ram() // MIB
    lines = Path("/proc/meminfo").read_text().splitlines()
    return int(next(line.split()[1] for line in lines if line.startswith("MemAvailable:"))) // 1024


def _windows_available_ram() -> int:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (name, ctypes.c_uint64) for name in
            ("total", "free", "page", "free_page", "virtual", "free_virtual", "extended")]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise HardwareError("No se pudo medir la RAM.")
    return status.free
