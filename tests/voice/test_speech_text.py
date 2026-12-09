import pytest

from agro.voice.numbers import words
from agro.voice.speech_text import ON_SCREEN, chunks, to_speech


@pytest.mark.parametrize(("number", "spoken"), [
    (0, "cero"), (16, "dieciséis"), (21, "veintiuno"), (35, "treinta y cinco"), (100, "cien"),
    (101, "ciento uno"), (555, "quinientos cincuenta y cinco"), (1000, "mil"), (2026, "dos mil veintiséis"),
    (21000, "veintiún mil"), (31000, "treinta y un mil"), (1_000_000, "un millón"),
    (2_500_000, "dos millones quinientos mil"),
])
def test_numbers_in_spanish(number: int, spoken: str) -> None:
    assert words(number) == spoken


def test_code_and_tables_stay_on_screen() -> None:
    text = "He cambiado `server.py`:\n```python\nprint('hola')\n```\n| a | b |\n|---|---|\n| 1 | 2 |"
    assert to_speech(text) == f"He cambiado server punto py: {ON_SCREEN}"


def test_markdown_paths_and_links_are_spoken_plainly() -> None:
    text = "## Hecho\n- **Guardado** en C:\\Users\\Ana\\AGRO\\cerebro y en [la guía](https://x.org/a)."
    assert to_speech(text) == "Hecho Guardado en una ruta y en la guía."


def test_figures_units_dates_and_acronyms() -> None:
    assert to_speech("Escribe a 48.2 tok/s con 1.024 MB de VRAM libre.") == (
        "Escribe a cuarenta y ocho coma dos tokens por segundo con mil veinticuatro megas de uve ram libre.")
    assert to_speech("El 2026-12-09 a las 14:30 subió un 75%.") == (
        "El nueve de diciembre de dos mil veintiséis a las catorce y treinta subió un setenta y cinco por ciento.")
    assert to_speech("La API de la GPU va bien, el usuario.") == "La a pe i de la ge pe u va bien, el usuario."


def test_sentences_are_split_for_streaming_and_short_ones_merged() -> None:
    text = "Vale. Lo miro ahora mismo y te digo qué falla en el arranque del motor. ¿Lo cambio yo o prefieres tú?"
    assert chunks(text) == ["Vale. Lo miro ahora mismo y te digo qué falla en el arranque del motor.",
                            "¿Lo cambio yo o prefieres tú?"]


def test_numbers_never_swallow_the_next_word_and_negatives_are_said() -> None:
    from agro.voice.speech_text import to_speech

    assert to_speech("Mira el 10 (ver nota).") == "Mira el diez (ver nota)."
    assert to_speech("Bajó un -5 % y luego −3.") == "Bajó un menos cinco por ciento y luego menos tres."
    assert to_speech("Son 64 tok/s.") == "Son sesenta y cuatro tokens por segundo."


def test_impossible_dates_are_left_alone_and_code_with_folders_is_named() -> None:
    from agro.voice.speech_text import to_speech

    assert "de febrero" not in to_speech("Fecha 2026-02-30.") and "de diciembre" not in to_speech("Fecha 2026-12-99.")
    assert "nueve de diciembre" in to_speech("Fecha 2026-12-09.")
    assert to_speech("Abre `agro/app/server.py`.") == "Abre server punto py."
