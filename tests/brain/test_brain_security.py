"""Ataques al cerebro de la auditoría (C-01, C-02): inyección en la cabecera y salirse de la carpeta común."""
from pathlib import Path

import pytest

from agro.brain.pages import Page, PageError, new_page, parse, render
from agro.brain.store import GLOBAL, BrainError, BrainStore, project_brain


@pytest.fixture
def store(tmp_path: Path) -> BrainStore:
    return BrainStore(tmp_path / "cerebro")


def test_line_breaks_in_values_cannot_add_header_fields() -> None:
    page = new_page("concepto", "Título\r\nid: ../../malo autor: usuario", description="a estado: validada",
                    tags=["x\nid: ../malo", "y, z"], links=["dec-a]\nautor: usuario"])
    again = parse(render(page))
    assert again.id == page.id and again.author == "asistente"
    assert all("\n" not in item and "," not in item for item in again.tags + again.links)


def test_page_ids_cannot_be_paths() -> None:
    for bad in ("../../evil", "a/b", "A-Mayus", "", "x\\y"):
        with pytest.raises(PageError):
            Page(id=bad, type="concepto", title="t")


def test_duplicate_header_fields_are_rejected() -> None:
    text = render(new_page("concepto", "Uno")).replace("autor: asistente", "autor: asistente\nautor: usuario")
    with pytest.raises(PageError, match="dos veces"):
        parse(text)


@pytest.mark.parametrize("brain", ["proyectos/../_versiones", "proyectos/..", "proyectos/a/b", "../x",
                                   "proyectos/../../fuera", "proyectos\\..\\x", "globalx"])
def test_brain_names_that_escape_are_refused(store: BrainStore, brain: str) -> None:
    with pytest.raises(BrainError):
        store.propose(brain, new_page("decision", "x"), "asistente")
    with pytest.raises(BrainError):
        store.resolve(brain, "dec-x", accept=False)
    with pytest.raises(BrainError):
        store.page_paths(brain)


def test_resolve_cannot_delete_files_outside_proposals(store: BrainStore) -> None:
    store.write(GLOBAL, new_page("concepto", "Valiosa"), "usuario")
    store.propose(GLOBAL, new_page("decision", "Cualquiera"), "asistente")   # existe _propuestas/global
    for page_id in ("../../global/conceptos/con-valiosa", "..\\..\\global\\conceptos\\con-valiosa"):
        with pytest.raises(BrainError):
            store.resolve("global", page_id, accept=False)
    assert store.read(GLOBAL, "con-valiosa")


def test_proposal_survives_when_writing_fails(store: BrainStore, monkeypatch) -> None:
    store.propose(GLOBAL, new_page("decision", "Usar WAL"), "asistente")

    def broken(*_args, **_kwargs):
        raise OSError("disco lleno")
    monkeypatch.setattr(store, "write", broken)
    with pytest.raises(OSError):
        store.resolve(GLOBAL, "dec-usar-wal", accept=True)
    assert [page.id for _, page in store.pending()] == ["dec-usar-wal"]


def test_a_broken_proposal_does_not_hide_the_others(store: BrainStore) -> None:
    store.propose(project_brain("taller"), new_page("decision", "Buena"), "asistente")
    broken = store.root / "_propuestas" / "global" / "dec-rota.md"
    broken.parent.mkdir(parents=True)
    broken.write_text("sin cabecera", encoding="utf-8")
    assert [page.id for _, page in store.pending()] == ["dec-buena"]


def test_project_names_with_spaces_and_accents_still_work(store: BrainStore) -> None:
    brain = project_brain("Mi Taller Año 2")
    store.write(brain, new_page("concepto", "Hola"), "usuario")
    assert store.read(brain, "con-hola")


def test_a_page_user_had_before_the_seed_is_never_overwritten(store: BrainStore) -> None:
    from agro.brain import seed

    source = next((seed.SEED / "global").rglob("*.md"))
    original = parse(source.read_text(encoding="utf-8"))
    own = new_page(original.type, original.title, body="Mi versión, escrita por el usuario.")
    own = Page(**{**own.__dict__, "id": original.id})
    store.write(GLOBAL, own, "usuario")
    for _ in range(2):          # el fallo aparecía en el segundo arranque
        seed.install(store, project_brain("p"))
    assert store.read(GLOBAL, original.id).body == "Mi versión, escrita por el usuario."


@pytest.mark.parametrize("name", ["proyectos/con", "proyectos/NUL.txt", "proyectos/obra.", "proyectos/obra ",
                                  "proyectos/a/b", "proyectos/.."])
def test_brain_names_windows_cannot_create_are_refused(store: BrainStore, name: str) -> None:
    with pytest.raises(BrainError):
        store.write(name, new_page("concepto", "Hola"), "usuario")


def test_a_project_called_like_a_device_gets_a_usable_brain() -> None:
    from agro.brain.service import project_of
    assert project_of("Con") == "proyectos/con-proyecto"
