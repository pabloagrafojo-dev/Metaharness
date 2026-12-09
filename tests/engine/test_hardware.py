"""Lectura de la salida de nvidia-smi."""
import pytest

from agro.engine.hardware import GpuMemory, HardwareError, parse_gpu_memory


def test_parses_total_and_free() -> None:
    assert parse_gpu_memory("24564, 22612\n") == GpuMemory(total_mib=24564, free_mib=22612)


def test_unexpected_output_is_an_error() -> None:
    with pytest.raises(HardwareError):
        parse_gpu_memory("NVIDIA-SMI has failed")
