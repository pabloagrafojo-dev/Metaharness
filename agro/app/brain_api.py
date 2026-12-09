"""Rutas del cerebro para la interfaz: grafo, búsqueda, páginas y propuestas pendientes."""
from __future__ import annotations

import logging
from typing import Any

from ..brain import doubts, seed
from ..brain.activity import activity
from ..brain.graph import graph
from ..brain.pages import TYPES, PageError, new_page
from ..brain.review import review
from ..brain.search import search
from ..brain.service import brain_index, project_of, scope
from ..brain.store import GLOBAL
from ..workspace.project import current_workspace
from ..workspace.registry import HOME_PROJECT

log = logging.getLogger("agro.brain")


def prepare() -> None:
    """Al arrancar: instala la semilla que falte y pone el índice al día."""
    index = brain_index()
    added = seed.install(index.store, project_of(HOME_PROJECT))
    changed = index.sync()
    log.info("Cerebro en %s: %d páginas de semilla nuevas, %d cambios indexados", index.store.root, len(added),
             changed)


def brain_graph(query: dict[str, str]) -> dict[str, Any]:
    index = brain_index()
    workspace = current_workspace()
    data = graph(index, scope(workspace.name, query.get("ambito", "todo")))
    return {**data, "root": str(index.store.root), "project": project_of(workspace.name),
            "pending": len(index.store.pending())}


def brain_search(query: dict[str, str]) -> dict[str, Any]:
    text = query.get("q", "").strip()
    if not text:
        return {"hits": []}
    hits = search(brain_index(), text, scope(current_workspace().name, query.get("ambito", "todo")), limit=20)
    return {"hits": [hit.__dict__ for hit in hits]}


def brain_page(query: dict[str, str]) -> dict[str, Any]:
    key = query.get("key", "")
    brain, _, page_id = key.rpartition("/")
    page = brain_index().store.read(brain, page_id)
    return {"key": key, "brain": brain, "id": page.id, "type": page.type, "typeName": TYPES[page.type][1],
            "title": page.title, "description": page.description, "body": page.body, "tags": page.tags,
            "links": page.links, "status": page.status, "author": page.author, "source": page.source,
            "created": page.created}


def brain_pending(query: dict[str, str]) -> dict[str, Any]:
    return {"pending": [{"brain": brain, "id": page.id, "type": page.type, "typeName": TYPES[page.type][1],
                         "title": page.title, "description": page.description, "body": page.body,
                         "author": page.author} for brain, page in brain_index().store.pending()]}


def brain_resolve(payload: dict[str, Any]) -> dict[str, Any]:
    brain, page_id, accept = payload.get("brain"), payload.get("id"), payload.get("accept")
    if not isinstance(brain, str) or not isinstance(page_id, str) or not isinstance(accept, bool):
        raise ValueError("Falta el cerebro, la página o la decisión.")
    brain_index().store.resolve(brain, page_id, accept)
    brain_index().fresh()
    return brain_pending({})


def brain_write(payload: dict[str, Any]) -> dict[str, Any]:
    """Página escrita por el usuario desde la interfaz: entra validada."""
    title, body = payload.get("titulo"), payload.get("contenido")
    if not isinstance(title, str) or not title.strip() or not isinstance(body, str) or not body.strip():
        raise ValueError("Falta el título o el contenido.")
    brain = GLOBAL if payload.get("ambito") == "global" else project_of(current_workspace().name)
    try:
        page = new_page(str(payload.get("tipo", "concepto")), title, description=str(payload.get("descripcion", "")),
                        body=body)
    except PageError as error:
        raise ValueError(str(error)) from error
    brain_index().store.save(brain, page, author="usuario")
    brain_index().fresh()
    return {"key": f"{brain}/{page.id}"}


def brain_list(query: dict[str, str]) -> dict[str, Any]:
    """Páginas de un tipo (por ejemplo, las skills) del cerebro global y del proyecto activo."""
    kind = query.get("tipo", "")
    brains = scope(current_workspace().name, query.get("ambito", "todo"))
    store = brain_index().store
    pages = [{"key": f"{brain}/{page.id}", "brain": brain, "id": page.id, "title": page.title,
              "description": page.description, "author": page.author, "tags": page.tags, "status": page.status}
             for brain in brains for _, page in store.pages(brain) if not kind or page.type == kind]
    return {"pages": sorted(pages, key=lambda item: item["title"].lower())}


def brain_doubts(query: dict[str, str]) -> dict[str, Any]:
    found = doubts.pending(brain_index().store, scope(current_workspace().name, "todo"))
    return {"doubts": [{"brain": brain, "id": page.id, "title": page.title, "body": page.body,
                        "created": page.created} for brain, page in found]}


def brain_answer(payload: dict[str, Any]) -> dict[str, Any]:
    brain, page_id, text = payload.get("brain"), payload.get("id"), payload.get("answer")
    if not all(isinstance(value, str) for value in (brain, page_id, text)):
        raise ValueError("Falta la duda o la respuesta.")
    doubts.answer(brain_index().store, brain, page_id, text)
    brain_index().fresh()
    return brain_doubts({})


GET_ROUTES = {"api/brain/graph": brain_graph, "api/brain/list": brain_list, "api/brain/search": brain_search,
              "api/brain/page": brain_page,
              "api/brain/pending": brain_pending, "api/brain/doubts": brain_doubts,
              "api/brain/review": lambda query: review(brain_index()),
              "api/brain/activity": lambda query: activity(brain_index().store)}
POST_ROUTES = {"/api/brain/resolve": brain_resolve, "/api/brain/write": brain_write,
               "/api/brain/doubts/answer": brain_answer}
