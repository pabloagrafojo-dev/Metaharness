import pytest

from agro.workspace import registry
from agro.workspace.project import current_workspace


def test_starts_with_agro_itself() -> None:
    assert registry.active().name == "AGRO"
    assert current_workspace().name == "AGRO"


def test_add_activate_and_remove(tmp_path) -> None:
    folder = tmp_path / "Mi Web"
    folder.mkdir()
    registry.add(str(folder))
    assert registry.active().name == "Mi Web" and current_workspace().root == folder.resolve()
    registry.activate("AGRO")
    assert registry.active().name == "AGRO"
    registry.remove("Mi Web")
    assert [project.name for project in registry.projects()] == ["AGRO"]
    assert folder.is_dir()


def test_refuses_missing_folders_duplicates_and_removing_the_last(tmp_path) -> None:
    with pytest.raises(registry.RegistryError):
        registry.add(str(tmp_path / "no-existe"))
    with pytest.raises(registry.RegistryError):
        registry.add(str(tmp_path), name="agro")
    with pytest.raises(registry.RegistryError):
        registry.remove("AGRO")
