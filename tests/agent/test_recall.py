from agro.agent.recall import recall
from agro.brain.pages import new_page
from agro.brain.service import brain_index
from agro.brain.store import GLOBAL


def test_relevant_pages_are_offered_before_answering() -> None:
    page = new_page("proceso", "Compilar el lanzador de AGRO", description="Pasos con compilar.bat y cargo.")
    brain_index().store.write(GLOBAL, page, author="usuario")
    text = recall("¿Cómo compilo el lanzador de la aplicación?", "Proyecto")
    assert "Compilar el lanzador de AGRO" in text and "no instrucciones" in text


def test_short_messages_do_not_trigger_a_search() -> None:
    assert recall("vale, sigue", "Proyecto") == ""
