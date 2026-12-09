"""Cola de dudas: lo que AGRO no sabe y no corre prisa. Las anota como páginas «pregunta» en borrador
para no interrumpir al usuario; él las contesta cuando quiere y la respuesta queda en el cerebro."""
from __future__ import annotations

from dataclasses import replace

from .pages import Page, new_page
from .store import BrainError, BrainStore

OPEN = "borrador"


def add(store: BrainStore, brain: str, question: str, context: str, why: str) -> Page:
    body = f"## Contexto\n{context.strip()}\n\n## Por qué importa\n{why.strip()}"
    page = new_page("pregunta", question, description="Duda de AGRO para el usuario", body=body, tags=["duda"],
                    status=OPEN)
    if store.path_of(brain, page).exists():
        raise BrainError(f"Ya hay una duda anotada con ese título: {brain}/{page.id}.")
    store.write(brain, page, author="asistente")
    return page


def pending(store: BrainStore, brains: list[str]) -> list[tuple[str, Page]]:
    return [(brain, page) for brain in brains for _, page in store.pages(brain)
            if page.type == "pregunta" and page.status == OPEN]


def answer(store: BrainStore, brain: str, page_id: str, text: str) -> Page:
    if not text.strip():
        raise BrainError("Escribe la respuesta.")
    page = store.read(brain, page_id)
    if page.type != "pregunta" or page.status != OPEN:
        raise BrainError("Esa página no es una duda abierta.")
    answered = replace(page, status="validada", body=f"{page.body}\n\n## Respuesta del usuario\n{text.strip()}")
    store.write(brain, answered, author="usuario")
    return answered
