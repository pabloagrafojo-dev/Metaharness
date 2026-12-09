"""Ciclo de vida del motor con un llama-server falso."""
import os
import socket
import stat
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest
from builders import write_gguf

from agro.engine import hardware, settings
from agro.engine.drivers import llama
from agro.engine.manager import EngineManager, EngineState

MIB = 1024 ** 2
FAKE = Path(__file__).with_name("fake_llama_server.py")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for_port(port: int) -> None:
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return
        except OSError:
            time.sleep(0.05)
    raise AssertionError("el motor falso no llegó a escuchar")


@pytest.fixture
def engine_setup(tmp_path: Path, monkeypatch):
    port = free_port()
    launcher = tmp_path / "llama-server"
    launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    launcher.chmod(launcher.stat().st_mode | stat.S_IEXEC)
    tensors = [("token_embd.weight", 4 * MIB), ("blk.0.ffn_up_exps.weight", 8 * MIB)]
    model = write_gguf(tmp_path / "modelo.gguf", tensors)
    settings.save(settings.EngineSettings(server=str(launcher), model=str(model), vision="", port=port))
    monkeypatch.setenv("AGRO_ENGINE_URL", f"http://127.0.0.1:{port}/v1")
    monkeypatch.setattr(hardware, "gpu_memory", lambda index=0: hardware.GpuMemory(24_000, 22_000))
    return port


@pytest.mark.skipif(os.name == "nt", reason="el lanzador falso es un guion de shell")
def test_starts_waits_and_stops_its_own_engine(engine_setup) -> None:
    manager = EngineManager()
    ready = manager.ensure_ready(timeout_s=20)
    assert ready.state is EngineState.READY and ready.model == "qwen4-35b-a3b"
    assert ready.whole_gpu and ready.expert_cache_mib == 0   # el modelo de prueba cabe entero en la GPU
    manager.stop()
    assert manager.status().state is EngineState.OFF


def test_an_engine_served_by_another_program_is_reused_and_never_stopped(engine_setup) -> None:
    other = subprocess.Popen([sys.executable, str(FAKE), "--port", str(engine_setup), "--alias", "qwen4-35b-a3b"])
    try:
        wait_for_port(engine_setup)
        manager = EngineManager()
        assert manager.ensure_ready(timeout_s=20).state is EngineState.EXTERNAL
        manager.stop()
        assert other.poll() is None
    finally:
        other.kill()


def test_missing_model_is_reported(engine_setup, tmp_path: Path) -> None:
    current = settings.load()
    settings.save(settings.EngineSettings(server=current.server, model=str(tmp_path / "no.gguf"), vision="",
                                          port=current.port))
    status = EngineManager().start()
    assert status.state is EngineState.FAILED and "modelo" in status.detail


def test_discovers_llama_and_the_q8_model_in_the_hugging_face_cache(tmp_path: Path) -> None:
    (tmp_path / "llama.cpp").mkdir()
    server = tmp_path / "llama.cpp" / ("llama-server.exe" if os.name == "nt" else "llama-server")
    server.touch()
    snapshot = tmp_path / ".cache" / "huggingface" / "hub" / "models--unsloth--Qwen4" / "snapshots" / "abc"
    (snapshot / "UD-Q8_K_XL").mkdir(parents=True)
    first = snapshot / "UD-Q8_K_XL" / "Qwen4-UD-Q8_K_XL-00001-of-00002.gguf"
    first.touch()
    (snapshot / "mmproj-F16.gguf").touch()
    found = settings.discover(tmp_path)
    assert (found.server, found.model, found.vision) == (str(server), str(first), str(snapshot / "mmproj-F16.gguf"))


def test_llama_command_carries_the_memory_split(tmp_path: Path) -> None:
    config = settings.EngineSettings(server="llama-server", model="m.gguf", vision="v.gguf")
    command = llama.command(config, expert_cache_mib=14848, log=tmp_path / "motor.log")
    assert command[command.index("--moe-cache-mib") + 1] == "14848"
    assert command[command.index("-c") + 1] == "147456"
    assert "--cpu-moe" in command and command[command.index("--mmproj") + 1] == "v.gguf"


@pytest.mark.skipif(os.name == "nt", reason="el lanzador falso es un guion de shell")
def test_speed_test_with_and_without_mtp(engine_setup) -> None:
    from agro.engine import bench

    manager = EngineManager()
    manager.ensure_ready(timeout_s=20)
    plain = bench.run()
    manager.stop()
    settings.save(replace(settings.load(), mtp=True))
    manager.ensure_ready(timeout_s=20)
    with_mtp = bench.run()
    manager.stop()
    assert (plain["mtp"], plain["write_tok_s"], plain["draft_acceptance"]) == (False, 90.0, None)
    assert (with_mtp["mtp"], with_mtp["write_tok_s"], with_mtp["draft_acceptance"]) == (True, 126.0, 0.8)
    assert [item["mtp"] for item in bench.history()] == [True, False]


def test_mtp_adds_its_flag_and_its_own_first_start_margin(tmp_path: Path) -> None:
    from agro.engine import planner
    from agro.engine.catalog import describe_model

    config = settings.EngineSettings(server="llama-server", model="m.gguf", vision="", mtp=True)
    command = llama.command(config, expert_cache_mib=12800, log=tmp_path / "motor.log")
    assert command[command.index("--spec-type") + 1] == "draft-mtp"
    model = describe_model(write_gguf(tmp_path / "m.gguf", [("token_embd.weight", 4 * MIB)]))
    assert planner.first_start_cost_mib(model, 147456, mtp=True) - planner.first_start_cost_mib(model, 147456) \
        == planner.MTP_FIRST_START_MIB


def test_lists_installed_models_once_each(tmp_path: Path) -> None:
    q4 = tmp_path / "models" / "Qwen4-35B-A3B-UD-Q4_K_M"
    q4.mkdir(parents=True)
    for name in ("Qwen4-UD-Q4_K_M-00001-of-00002.gguf", "Qwen4-UD-Q4_K_M-00002-of-00002.gguf", "mmproj-F16.gguf"):
        (q4 / name).write_bytes(b"GGUF")
    snapshot = tmp_path / ".cache" / "huggingface" / "hub" / "models--unsloth--Q" / "snapshots" / "abc"
    (snapshot / "UD-Q8_K_XL").mkdir(parents=True)
    (snapshot / "UD-Q8_K_XL" / "Qwen4-UD-Q8_K_XL-00001-of-00002.gguf").write_bytes(b"GGUF")
    (snapshot / "mmproj-F16.gguf").write_bytes(b"GGUF")
    models = settings.available_models(tmp_path)
    assert [model["name"] for model in models] == ["Qwen4-UD-Q4_K_M", "Qwen4-UD-Q8_K_XL"]
    assert all(model["vision"].endswith("mmproj-F16.gguf") for model in models)


def test_a_model_that_fits_runs_whole_on_the_gpu(tmp_path: Path) -> None:
    from agro.engine import planner
    from agro.engine.catalog import describe_model

    small = describe_model(write_gguf(tmp_path / "s.gguf", [("token_embd.weight", 4 * MIB),
                                                            ("blk.0.ffn_up_exps.weight", 8 * MIB)]))
    assert planner.fits_in_gpu(small, 8192, free_vram_mib=22_000)
    assert not planner.fits_in_gpu(small, 8192, free_vram_mib=1_000)
    config = settings.EngineSettings(server="llama-server", model="s.gguf", vision="")
    assert "--cpu-moe" not in llama.command(config, None, tmp_path / "motor.log")


def test_the_tuned_q8_split_reaches_llama(tmp_path: Path) -> None:
    config = settings.EngineSettings(server="llama-server", model="m.gguf", vision="", context=106496, threads=16,
                                     ubatch=4096, moe_cpu_share=0.75, cpu_mask="0xFFFF")
    command = llama.command(config, expert_cache_mib=13568, log=tmp_path / "motor.log")
    value = lambda flag: command[command.index(flag) + 1]   # noqa: E731
    assert (value("-ub"), value("-b"), value("--moe-cache-cpu-share"), value("-C"), value("-t")) == (
        "4096", "4096", "0.75", "0xFFFF", "16")
    whole = llama.command(config, None, tmp_path / "motor.log")
    assert "--moe-cache-cpu-share" not in whole          # sin reparto no hay fallos de caché que calcular


def test_choosing_a_model_applies_the_split_measured_for_it(tmp_path: Path) -> None:
    from agro.app import settings_api
    from agro.app.config import load_settings

    q8, q4 = tmp_path / "q8.gguf", tmp_path / "q4.gguf"
    for path in (q8, q4):
        path.write_bytes(b"GGUF")
    settings.save(settings.EngineSettings(server=str(q4), model=str(q4), vision=""))
    profiles = load_settings().data_dir / settings.PROFILES_FILE
    profiles.write_text('{"q8.gguf": {"context": 106496, "ubatch": 4096, "moe_cpu_share": 0.75, "port": 1}}',
                        encoding="utf-8")
    settings_api.save_engine({"model": str(q8), "context": "147456"})
    chosen = settings.load()
    assert (chosen.context, chosen.ubatch, chosen.moe_cpu_share, chosen.port) == (106496, 4096, 0.75, 8080)
    settings_api.save_engine({"model": str(q8), "context": "120000"})     # mismo modelo: manda lo escrito
    assert settings.load().context == 120000
    settings_api.save_engine({"model": str(q4)})            # vuelta al Q4: sus valores, no los del Q8
    back = settings.load()
    assert (back.context, back.ubatch, back.moe_cpu_share) == (settings.DEFAULT_CONTEXT, 1024, 0.0)
    settings_api.save_engine({"model": str(q8)})            # y el Q8 recuerda su último contexto
    assert (settings.load().context, settings.load().ubatch) == (120000, 4096)
    with pytest.raises(ValueError):
        settings_api.save_engine({"cpu_mask": "0xFFFF; calc.exe"})


def test_a_moment_without_answer_does_not_spoil_the_measured_split(monkeypatch, tmp_path: Path) -> None:
    """Un corte de 3 s con el motor listo no lo devuelve a «arrancando» ni vuelve a medir el coste fijo."""
    from agro.engine import client

    settings.save(settings.EngineSettings(server="s", model=str(tmp_path / "m.gguf"), vision=""))
    manager = EngineManager()
    manager._process = type("Vivo", (), {"poll": lambda self: None})()
    manager._status = manager._status.__class__(EngineState.READY, "", "m", 13568, 1200)
    recorded = []
    monkeypatch.setattr(manager, "_record_fixed_cost", lambda config: recorded.append(config))

    def busy():
        raise client.EngineError("ocupado")
    monkeypatch.setattr(client, "active_model", busy)
    assert manager.status().state is EngineState.READY and manager.status().expert_cache_mib == 13568
    monkeypatch.setattr(client, "active_model", lambda: "m")
    monkeypatch.setattr(hardware, "gpu_memory", lambda index=0: hardware.GpuMemory(24_000, 1_200))
    assert manager.status().state is EngineState.READY and recorded == []


def test_a_value_changed_together_with_the_model_is_kept_and_mtp_belongs_to_each_model(tmp_path: Path) -> None:
    from agro.app import settings_api

    q8, q4 = tmp_path / "q8.gguf", tmp_path / "q4.gguf"
    for path in (q8, q4):
        path.write_bytes(b"GGUF")
    settings.save(settings.EngineSettings(server=str(q4), model=str(q4), vision="", mtp=True))
    settings_api.save_engine({"model": str(q8), "context": "65536"})       # cambiado a la vez: se respeta
    chosen = settings.load()
    assert chosen.context == 65536 and chosen.mtp is False                 # MTP era del Q4, no del Q8
    settings_api.save_engine({"model": str(q4)})
    assert settings.load().mtp is True
    with pytest.raises(ValueError, match="llama-server"):
        settings_api.save_engine({"server": str(q8)})


def test_starting_the_engine_never_waits_for_itself(monkeypatch) -> None:
    """start() tiene el candado mientras observa: observar no puede volver a esperarlo (se colgaba AGRO)."""
    import threading

    from agro.engine import client as engine_client
    from agro.engine.manager import EngineManager, EngineState

    def offline():
        raise engine_client.EngineError("sin motor")
    monkeypatch.setattr(engine_client, "active_model", offline)
    manager = EngineManager()
    outcome = []
    worker = threading.Thread(target=lambda: outcome.append(manager.start()), daemon=True)
    worker.start()
    worker.join(5)
    assert not worker.is_alive() and outcome[0].state is EngineState.FAILED     # sin llama-server configurado
    assert manager.status().state is EngineState.FAILED
