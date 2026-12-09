import pytest

from agro.flows import store
from agro.workspace.project import Workspace


def machine():
    nodes = [{"id": "a", "kind": "start", "title": "Inicio"}, {"id": "b", "kind": "agent", "title": "Plan"},
             {"id": "c", "kind": "end", "title": "Fin"}]
    return nodes, [["a", "b"], ["b", "c"]]


def test_save_list_read_and_version(tmp_path) -> None:
    workspace = Workspace("P", tmp_path)
    nodes, edges = machine()
    first = store.save(workspace, "Cambio rápido", nodes, edges)
    second = store.save(workspace, "Cambio rápido", nodes, edges)
    assert (first["version"], second["version"]) == (1, 2)
    assert (tmp_path / "flujos" / "cambio-rapido.json").is_file()
    assert store.list_flows(workspace) == [{"id": "cambio-rapido", "name": "Cambio rápido", "version": 2,
                                           "steps": 3, "updated": second["updated"]}]
    assert [step["needs"] for step in store.read(workspace, "cambio-rapido")["steps"]] == [[], ["a"], ["b"]]


def test_refuses_cycles_and_dangling_edges(tmp_path) -> None:
    workspace = Workspace("P", tmp_path)
    nodes, _ = machine()
    with pytest.raises(store.FlowError):
        store.save(workspace, "Ciclo", nodes, [["a", "b"], ["b", "a"]])
    with pytest.raises(store.FlowError):
        store.save(workspace, "Suelta", nodes, [["a", "x"]])


def test_canvas_positions_and_colours_cannot_carry_markup(tmp_path) -> None:
    from agro.workspace.project import Workspace

    workspace = Workspace("demo", tmp_path)
    nodes = [{"id": "a", "kind": "start", "title": "Inicio", "x": '1px" onmouseover="alert(1)', "y": float("nan"),
              "color": 'red" onload="x'}, {"id": "b", "kind": "end", "title": "Fin", "x": 10, "y": 20, "color": "#fff"}]
    flow = store.save(workspace, "Limpia", nodes, [["a", "b"]])
    first, second = flow["canvas"]["nodes"]
    assert (first["x"], first["y"], "color" in first) == (0.0, 0.0, False)
    assert (second["x"], second["y"], second["color"]) == (10.0, 20.0, "#fff")
