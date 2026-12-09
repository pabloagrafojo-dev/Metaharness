import zipfile

from agro.app import backup
from agro.app.config import load_settings
from agro.brain.store import default_root


def test_backup_keeps_brain_and_own_data_but_not_caches(monkeypatch) -> None:
    brain, data = default_root(), load_settings().data_dir
    (brain / "global" / "procesos").mkdir(parents=True)
    (brain / "global" / "procesos" / "proc-a.md").write_text("hola", encoding="utf-8")
    (brain / "_indice").mkdir()
    (brain / "_indice" / "cerebro.sqlite").write_bytes(b"x")
    (data / "webview").mkdir(parents=True)
    (data / "webview" / "cache.json").write_text("{}", encoding="utf-8")
    (data / "motor.json").write_text("{}", encoding="utf-8")
    (data / "servidor.log").write_text("ruido", encoding="utf-8")
    made = backup.create()
    with zipfile.ZipFile(backup.folder() / made["name"]) as archive:
        assert sorted(archive.namelist()) == ["cerebro/global/procesos/proc-a.md", "datos/motor.json"]
    assert backup.listing()["copies"][0]["name"] == made["name"]


def test_daily_backup_only_when_the_last_is_old(monkeypatch) -> None:
    default_root().mkdir(parents=True)
    backup.daily()
    backup.daily()
    assert len(backup.listing()["copies"]) == 1


def test_a_live_database_is_copied_whole_and_odd_zips_do_not_break_the_list(tmp_path) -> None:
    import sqlite3
    import zipfile

    from agro.app.storage import open_database

    with open_database() as db:
        db.execute("CREATE TABLE notas(texto TEXT)")
        db.execute("INSERT INTO notas VALUES ('dentro del WAL')")
    reader = sqlite3.connect(load_settings().data_dir / "studio.sqlite")      # conexión abierta, como en marcha
    made = backup.create()
    (backup.folder() / "agro-copia-mia.zip").write_bytes(b"x")
    assert [item["name"] for item in backup.listing()["copies"]] == [made["name"]]
    with zipfile.ZipFile(backup.folder() / made["name"]) as archive:
        archive.extract("datos/studio.sqlite", tmp_path)
    copy = sqlite3.connect(tmp_path / "datos" / "studio.sqlite")
    assert copy.execute("SELECT texto FROM notas").fetchall() == [("dentro del WAL",)]
    reader.close()
    copy.close()
