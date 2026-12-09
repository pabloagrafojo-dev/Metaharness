from dataclasses import replace
from pathlib import Path

import pytest

from agro.brain.graph import graph
from agro.brain.index import BrainIndex
from agro.brain.pages import PageError, new_page, parse, render
from agro.brain.search import search
from agro.brain.store import GLOBAL, BrainError, BrainStore, project_brain


@pytest.fixture
def store(tmp_path: Path) -> BrainStore:
    return BrainStore(tmp_path / "cerebro")


def test_page_round_trip() -> None:
    page = new_page("concepto", "Búsqueda híbrida", description="Palabras y vectores", body="Texto.",
                    tags=["memoria"], links=["dec-sqlite"])
    again = parse(render(page))
    assert again == page
    assert page.id == "con-busqueda-hibrida"


def test_bad_page_is_rejected() -> None:
    with pytest.raises(PageError):
        parse("sin cabecera")
    with pytest.raises(PageError):
        new_page("inventado", "x")


def test_decision_from_assistant_waits_for_review(store: BrainStore) -> None:
    state, _ = store.save(GLOBAL, new_page("decision", "Usar SQLite"), author="asistente")
    assert state == "propuesta"
    assert store.pages(GLOBAL) == []
    assert [page.id for _, page in store.pending()] == ["dec-usar-sqlite"]
    store.resolve(GLOBAL, "dec-usar-sqlite", accept=True)
    assert store.read(GLOBAL, "dec-usar-sqlite").status == "validada"
    assert store.pending() == []


def test_rewrite_keeps_previous_version(store: BrainStore) -> None:
    page = new_page("concepto", "Contexto")
    store.write(GLOBAL, page, "asistente")
    store.write(GLOBAL, page, "asistente")
    assert len(list((store.root / "_versiones").rglob("*.md"))) == 1
    assert (store.root / "registro.jsonl").read_text(encoding="utf-8").count("escribe") == 2


def test_unknown_brain_is_refused(store: BrainStore) -> None:
    with pytest.raises(BrainError):
        store.write("../fuera", new_page("concepto", "x"), "asistente")


def test_search_finds_by_words_and_by_meaning(store: BrainStore) -> None:
    store.write(GLOBAL, new_page("concepto", "Servidor local", body="El servidor escucha en 127.0.0.1."), "usuario")
    store.write(GLOBAL, new_page("concepto", "Tostadas", body="Pan con aceite."), "usuario")
    store.write(project_brain("agro"), new_page("proceso", "Compilar la app", body="Ejecuta compilar.bat."),
                "usuario")
    index = BrainIndex(store)
    assert search(index, "servidores")[0].title == "Servidor local"
    assert search(index, "compilar")[0].brain == "proyectos/agro"
    assert all(hit.brain == GLOBAL for hit in search(index, "compilar", brains=[GLOBAL]))


def test_index_follows_files(store: BrainStore) -> None:
    index = BrainIndex(store)
    path = store.write(GLOBAL, new_page("concepto", "Efímero"), "usuario")
    assert index.sync() == 1
    assert index.sync() == 0
    path.unlink()
    assert index.sync() == 1
    assert search(index, "efímero") == []


def test_graph_has_nodes_and_links(store: BrainStore) -> None:
    store.write(GLOBAL, new_page("concepto", "A", links=["con-b"]), "usuario")
    store.write(GLOBAL, new_page("concepto", "B"), "usuario")
    store.write(GLOBAL, new_page("concepto", "C", links=["no-existe"]), "usuario")
    data = graph(BrainIndex(store))
    assert len(data["nodes"]) == 3
    assert data["edges"] == [["global/con-a", "global/con-b"]]


def test_seed_installs_once_and_respects_deletions(store: BrainStore) -> None:
    from agro.brain.seed import install

    added = install(store, project_brain("agro"))
    assert "global/skill-usar-el-cerebro" in added
    assert any(key.startswith("proyectos/agro/") for key in added)
    store.path_of(GLOBAL, store.read(GLOBAL, "skill-usar-el-cerebro")).unlink()
    assert install(store, project_brain("agro")) == []


def test_seed_links_resolve(store: BrainStore) -> None:
    from agro.brain.seed import install

    install(store, project_brain("agro"))
    data = graph(BrainIndex(store))
    keys = {node["key"] for node in data["nodes"]}
    broken = [(page.id, link) for brain in store.brains() for _, page in store.pages(brain) for link in page.links
              if (link if link.startswith(("global/", "proyectos/")) else f"{brain}/{link}") not in keys]
    assert broken == []


def test_assistant_memory_tools(tmp_path: Path) -> None:
    from agro.tools import memory
    from agro.workspace.project import Workspace

    workspace = Workspace("Mi Proyecto", tmp_path)
    saved = memory.memory_save(workspace, {"tipo": "proceso", "titulo": "Arrancar el motor",
                                           "contenido": "Pulsa Encender en Ajustes."})
    assert saved == "Guardada proyectos/mi-proyecto/proc-arrancar-el-motor."
    proposal = memory.memory_save(workspace, {"tipo": "decision", "titulo": "Usar llama", "contenido": "Porque sí."})
    assert proposal.startswith("Guardada como propuesta")
    assert "proc-arrancar-el-motor" in memory.memory_search(workspace, {"consulta": "motor"})
    assert "Pulsa Encender" in memory.memory_read(workspace, {"id": "proc-arrancar-el-motor"})


def test_review_reports_what_consolidation_must_fix(store: BrainStore) -> None:
    from agro.brain.review import review

    store.write(GLOBAL, new_page("concepto", "Servidor local", body="Escucha en 127.0.0.1.",
                                 links=["con-no-existe"]), "usuario")
    store.write(GLOBAL, new_page("concepto", "Servidor local copia", body="Escucha en 127.0.0.1."), "usuario")
    store.write(GLOBAL, new_page("proceso", "Largo", body="x " * 4000), "usuario")
    report = review(BrainIndex(store))
    assert report["broken_links"] == [{"page": "global/con-servidor-local", "link": "global/con-no-existe"}]
    assert "global/proc-largo" in report["orphans"] and report["long_pages"] == ["global/proc-largo"]
    assert report["possible_duplicates"][0]["a"] == "global/con-servidor-local"


def test_seed_improvements_reach_untouched_pages_only(store: BrainStore, tmp_path: Path, monkeypatch) -> None:
    from agro.brain import seed

    source = tmp_path / "semilla"
    (source / "global").mkdir(parents=True)
    (source / "proyecto").mkdir()
    monkeypatch.setattr(seed, "SEED", source)
    first = new_page("proceso", "Uno", description="v1", author="semilla")
    second = new_page("proceso", "Dos", description="v1", author="semilla")
    for page in (first, second):
        (source / "global" / f"{page.id}.md").write_text(render(page), encoding="utf-8")
    seed.install(store, project_brain("agro"))
    store.write(GLOBAL, replace(second, description="mía"), "usuario")
    for page in (first, second):
        (source / "global" / f"{page.id}.md").write_text(render(replace(page, description="v2")), encoding="utf-8")
    assert seed.install(store, project_brain("agro")) == ["global/proc-uno"]
    assert store.read(GLOBAL, "proc-uno").description == "v2"
    assert store.read(GLOBAL, "proc-dos").description == "mía"


def test_doubts_wait_for_user_and_keep_his_answer(store: BrainStore) -> None:
    from agro.brain import doubts

    brain = project_brain("agro")
    page = doubts.add(store, brain, "¿Usamos uv en el instalador?", "Hay que elegir gestor.", "Afecta al tamaño.")
    assert [item.id for _, item in doubts.pending(store, [brain])] == [page.id]
    with pytest.raises(BrainError):
        doubts.add(store, brain, "¿Usamos uv en el instalador?", "", "")
    doubts.answer(store, brain, page.id, "Sí, uv.")
    assert doubts.pending(store, [brain]) == []
    answered = store.read(brain, page.id)
    assert answered.status == "validada" and answered.body.endswith("## Respuesta del usuario\nSí, uv.")


def test_activity_counts_changes_per_day_and_types(store: BrainStore) -> None:
    from datetime import date

    from agro.brain.activity import activity

    store.write(GLOBAL, new_page("proceso", "Uno"), "usuario")
    store.propose(GLOBAL, new_page("decision", "Dos"), "hermes")
    data = activity(store, date.today())
    assert data["growth"][-1]["changes"] == 2 and len(data["growth"]) == 14
    assert data["types"] == [{"type": "proceso", "name": "Proceso", "pages": 1}]
    assert [entry["verb"] for entry in data["recent"]] == ["propuso", "escribió"]


def test_editing_a_page_keeps_its_uses_and_search_sees_it_at_once(store: BrainStore) -> None:
    index = BrainIndex(store)
    store.write(GLOBAL, new_page("concepto", "Caché de vectores", body="Guardar en memoria."), "usuario")
    index.sync()
    index.count_use(["global/con-cache-de-vectores"])
    store.write(GLOBAL, new_page("concepto", "Caché de vectores", body="Lluvia de gaviotas sobre el puerto."),
                "usuario")
    found = search(index, "gaviotas puerto")
    assert found and found[0].id == "con-cache-de-vectores"
    node = next(item for item in graph(index)["nodes"] if item["id"] == "con-cache-de-vectores")
    assert node["uses"] == 1


def test_reading_a_page_goes_straight_to_its_file(store: BrainStore, monkeypatch) -> None:
    store.write(GLOBAL, new_page("proceso", "Directo"), "usuario")
    monkeypatch.setattr(BrainStore, "pages", lambda *_: pytest.fail("read() no recorre el cerebro"))
    assert store.read(GLOBAL, "proc-directo").title == "Directo"
    with pytest.raises(BrainError):
        store.read(GLOBAL, "proc-no-existe")
