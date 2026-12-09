"""Cada prueba usa su propia carpeta de datos."""
import pytest

from agro.engine import credentials


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    monkeypatch.setenv("AGRO_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("AGRO_BRAIN", str(tmp_path / "cerebro"))
    monkeypatch.setattr(credentials, "_backend", credentials._Memory())   # las claves no pasan de una prueba a otra
