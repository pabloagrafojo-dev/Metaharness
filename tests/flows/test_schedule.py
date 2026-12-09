from datetime import datetime
from pathlib import Path

import pytest

from agro.flows import runner, schedule, store
from agro.workspace.project import current_workspace


@pytest.fixture
def flow(tmp_path: Path, monkeypatch) -> str:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path / "p"))
    (tmp_path / "p").mkdir()
    store.save(current_workspace(), "Resumen", [{"id": "a", "kind": "start"}, {"id": "b", "kind": "end"}], [["a", "b"]])
    return "resumen"


def test_daily_runs_once_per_slot_and_catches_up_within_twelve_hours(flow: str, monkeypatch) -> None:
    started: list = []
    monkeypatch.setattr(runner, "start", lambda *args: started.append(args) or {"id": f"r{len(started)}"})
    schedule.save({"flow": flow, "request": "Resume el día", "kind": "diaria", "time": "08:00"})
    assert schedule.tick(datetime(2026, 12, 9, 7, 59)) == []
    assert schedule.tick(datetime(2026, 12, 9, 15, 0)) == ["r1"]      # el PC se encendió a las 15:00
    assert schedule.tick(datetime(2026, 12, 9, 16, 0)) == []
    assert schedule.tick(datetime(2026, 12, 10, 21, 0)) == []        # ya pasaron más de 12 horas
    assert started[0][3].root == current_workspace().root


def test_weekly_and_hourly_rules() -> None:
    weekly = {"enabled": True, "kind": "semanal", "time": "09:30", "days": [0], "last_run": None}
    assert schedule.due(weekly, datetime(2026, 12, 7, 9, 31))           # lunes
    assert not schedule.due(weekly, datetime(2026, 12, 8, 9, 31))       # martes
    hourly = {"enabled": True, "kind": "cada_horas", "hours": 3, "last_run": "2026-12-09T10:00:00"}
    assert not schedule.due(hourly, datetime(2026, 12, 9, 12, 59))
    assert schedule.due(hourly, datetime(2026, 12, 9, 13, 0))


def test_invalid_schedules_are_refused(flow: str) -> None:
    with pytest.raises(schedule.ScheduleError):
        schedule.save({"flow": flow, "request": "x", "kind": "semanal", "time": "09:00", "days": []})
    with pytest.raises(schedule.ScheduleError):
        schedule.save({"flow": flow, "request": "", "kind": "diaria", "time": "09:00"})


def test_a_folder_change_starts_the_machine_once(flow: str, tmp_path: Path, monkeypatch) -> None:
    inbox = tmp_path / "p" / "entrada"
    inbox.mkdir()
    (inbox / "viejo.txt").write_text("ya estaba", encoding="utf-8")
    started: list = []
    monkeypatch.setattr(runner, "start", lambda *args: started.append(args) or {"id": f"r{len(started)}"})
    monkeypatch.setattr(runner, "read", lambda run_id: {"status": "terminada"})
    schedule.save({"flow": flow, "request": "Procesa lo nuevo", "kind": "al_cambiar", "folder": "entrada"})
    assert schedule.tick() == []
    (inbox / "nuevo.txt").write_text("hola", encoding="utf-8")
    assert schedule.tick() == ["r1"]
    assert schedule.tick() == []        # se da por visto lo que cambió su propia ejecución
    assert schedule.tick() == []
    with pytest.raises(ValueError):
        schedule.save({"flow": flow, "request": "x", "kind": "al_cambiar", "folder": "../fuera"})


def test_watching_a_folder_ignores_git_and_sees_the_code(tmp_path) -> None:
    from agro.flows import schedule as watcher

    git = tmp_path / ".git" / "objects"
    git.mkdir(parents=True)
    for number in range(watcher.MAX_WATCHED_FILES + 10):
        (git / f"{number}").write_text("x", encoding="utf-8")
    (tmp_path / "codigo.py").write_text("uno", encoding="utf-8")
    entry = {"project": "p", "root": str(tmp_path), "folder": ""}
    before = watcher._fingerprint(entry)
    (tmp_path / "codigo.py").write_text("dos cambiado", encoding="utf-8")
    assert watcher._fingerprint(entry) != before
