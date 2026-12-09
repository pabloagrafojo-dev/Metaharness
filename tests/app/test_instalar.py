"""Pasos del instalador: proponer modelos que caben, traer datos y limpiar proyectos."""
import json
from pathlib import Path

from agro.app import instalar
from agro.app.config import load_settings


def test_only_models_that_exist_are_proposed_and_the_best_fitting_is_recommended() -> None:
    sizes = {"UD-Q8_K_XL": 40, "UD-Q6_K_XL": 30, "UD-Q4_K_XL": 22, "UD-Q3_K_XL": 0, "UD-Q2_K_XL": 13}
    found = instalar.proposals(24_000, 64_000, sizer=lambda repo, folder: sizes[folder] * instalar.GIB)
    assert [item["folder"] for item in found][:3] == ["UD-Q8_K_XL", "UD-Q6_K_XL", "UD-Q4_K_XL"]
    assert found[0].get("recommended") and "UD-Q3_K_XL" not in {item["folder"] for item in found}
    small = instalar.proposals(8_000, 16_000, sizer=lambda repo, folder: sizes[folder] * instalar.GIB)
    assert small[0]["folder"] == "UD-Q2_K_XL" and small[0].get("recommended")
    assert not any(item["fits"] for item in small if item["folder"] == "UD-Q8_K_XL")


def test_migration_brings_settings_and_chats_but_not_logs_caches_or_keys(tmp_path: Path) -> None:
    source = tmp_path / "vieja"
    (source / "webview" / "EBWebView" / "Default" / "Local Storage").mkdir(parents=True)
    (source / "webview" / "EBWebView" / "Default" / "Cache").mkdir(parents=True)
    (source / "webview" / "EBWebView" / "Default" / "Local Storage" / "leveldb.ldb").write_text("chats")
    (source / "webview" / "EBWebView" / "Default" / "Cache" / "basura").write_text("x")
    for name in ("motor.json", "cuadrillas.json", "servidor.log", "sesion.token", "mcp-claude-code.json"):
        (source / name).write_text("{}")
    (source / "proyectos.json").write_text(json.dumps({"active": "Perdido", "projects": [
        {"name": "AGRO", "root": str(source)}, {"name": "Perdido", "root": str(tmp_path / "x")},
        {"name": "Real", "root": str(tmp_path)}]}))
    instalar.migrate(source)
    data = load_settings().data_dir
    assert (data / "motor.json").is_file() and (data / "cuadrillas.json").is_file()
    assert not any((data / name).exists() for name in ("servidor.log", "sesion.token", "mcp-claude-code.json"))
    assert (data / "webview" / "EBWebView" / "Default" / "Local Storage" / "leveldb.ldb").is_file()
    assert not (data / "webview" / "EBWebView" / "Default" / "Cache").exists()
    projects = json.loads((data / "proyectos.json").read_text())
    assert [item["name"] for item in projects["projects"]] == ["AGRO", "Real"] and projects["active"] == "AGRO"
    # el propio AGRO se reancla a esta copia aunque la carpeta de la que vienen los datos siga existiendo
    assert projects["projects"][0]["root"] == str(instalar.PROJECT_ROOT)


def test_the_owner_name_is_set_at_install(tmp_path: Path) -> None:
    from agro.app import profile
    instalar.configure(name="Ana")
    assert profile.owner_name() == "Ana"
