"""Texto para hablar: lo que AGRO escribe no es lo que debe decir en voz alta (especificación 07).

Quita el formato, no lee código, tablas ni rutas (dice que están en pantalla), pasa cifras, unidades y siglas a
español hablado, y parte en frases para que la voz empiece antes de que el modelo termine."""
from __future__ import annotations

import re
from datetime import date

from .numbers import MONTHS, words

ON_SCREEN = "Te lo he dejado en pantalla."
UNITS = {"tok/s": "tokens por segundo", "GB": "gigas", "MB": "megas", "KB": "kilobytes", "GiB": "gigas",
         "MiB": "megas", "ms": "milisegundos", "s": "segundos", "min": "minutos", "h": "horas", "%": "por ciento",
         "°C": "grados", "€": "euros", "$": "dólares", "K": "mil"}
ACRONYMS = {"API": "a pe i", "APIs": "a pe is", "GPU": "ge pe u", "CPU": "ce pe u", "VRAM": "uve ram",
            "RAM": "ram", "PDF": "pe de efe", "MCP": "eme ce pe", "USB": "u ese be", "JSON": "yeison",
            "HTML": "hache te eme ele", "CSS": "ce ese ese", "URL": "u erre ele", "SQL": "ese cu ele",
            "LLM": "ele ele eme", "PC": "pe ce", "IA": "i a", "UI": "u i", "OK": "vale", "TTS": "te te ese",
            "STT": "ese te te", "MTP": "eme te pe", "GGUF": "ge ge u efe", "CUDA": "cuda", "AGRO": "agro"}
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÁÉÍÓÚÑ¿¡0-9])")
MIN_CHUNK = 40


def to_speech(text: str) -> str:
    """La respuesta entera convertida en lo que se dice."""
    moved = False
    if "```" in text:
        text, moved = re.sub(r"```.*?(```|$)", " ", text, flags=re.S), True
    lines = []
    for line in text.splitlines():
        if re.match(r"^\s*\|.*\|\s*$", line):       # tabla
            moved = True
            continue
        lines.append(re.sub(r"^\s*(#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|>\s*)", "", line))
    text = " ".join(line.strip() for line in lines if line.strip())
    text = re.sub(r"`([^`]*)`", lambda match: _code_span(match.group(1)), text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)           # enlaces: solo el texto
    text = re.sub(r"https?://\S+", "un enlace", text)
    text = re.sub(r"(?<!\w)(?:[A-Za-z]:\\|~?/)[\w.\\/-]+", "una ruta", text)
    text = re.sub(r"[*_~]{1,3}([^*_~]+)[*_~]{1,3}", r"\1", text)   # negrita, cursiva, tachado
    text = _dates(text)
    text = _times(text)
    text = _quantities(text)
    text = re.sub(r"\b[A-Z][A-Za-z]{1,5}\b", lambda match: ACRONYMS.get(match.group(0), match.group(0)), text)
    text = re.sub(r"\s+", " ", text).strip()
    if moved:
        text = f"{text} {ON_SCREEN}".strip()
    return text


def chunks(text: str) -> list[str]:
    """Frases listas para sintetizar, unidas si son muy cortas para que la voz no suene a trompicones."""
    pieces = [piece.strip() for piece in SENTENCE_END.split(to_speech(text)) if piece.strip()]
    merged: list[str] = []
    for piece in pieces:
        if merged and len(merged[-1]) < MIN_CHUNK:
            merged[-1] = f"{merged[-1]} {piece}"
        else:
            merged.append(piece)
    return merged


def _code_span(code: str) -> str:
    """Un nombre de archivo o de función se nombra; lo largo se deja en pantalla."""
    if len(code) <= 30 and re.fullmatch(r"[\w./\-]+", code):     # con carpeta: se dice solo el nombre
        name = code.rsplit("/", 1)[-1]
        return name.replace("_", " ").replace(".", " punto ")
    return "lo que te dejo en pantalla"


def _dates(text: str) -> str:
    def spoken(match: re.Match) -> str:
        year, month, day = (int(part) for part in match.groups())
        try:
            date(year, month, day)          # 2026-02-30 o el día 99 no son fechas: se dejan como están
        except ValueError:
            return match.group(0)
        return f"{words(day)} de {MONTHS[month - 1]} de {words(year)}"
    return re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", spoken, text)


def _times(text: str) -> str:
    def spoken(match: re.Match) -> str:
        hours, minutes = int(match.group(1)), int(match.group(2))
        if hours > 23 or minutes > 59:
            return match.group(0)
        return words(hours) + (f" y {words(minutes)}" if minutes else " en punto")
    return re.sub(r"\b(\d{1,2}):(\d{2})\b", spoken, text)


def _quantities(text: str) -> str:
    unit_pattern = "|".join(re.escape(unit) for unit in sorted(UNITS, key=len, reverse=True))

    def spoken(match: re.Match) -> str:
        sign, whole, decimals, unit = match.group(1), match.group(2), match.group(3), match.group(4)
        number = ("menos " if sign else "") + words(int(whole.replace(".", "")))
        if decimals:
            number += " coma " + (words(int(decimals)) if not decimals.startswith("0") else
                                  " ".join(words(int(digit)) for digit in decimals))
        return f"{number} {UNITS[unit]}" if unit else number
    # El espacio solo se come si detrás va una unidad: «10 (ver)» sigue siendo «diez (ver)». Un menos pegado al
    # número (y no a una palabra) es negativo: «-5 %», «−3».
    pattern = (rf"(?<![\w.,])(?:(?<![\w-])([-−]))?(\d{{1,3}}(?:\.\d{{3}})+|\d+)(?:[,.](\d+))?"
               rf"(?:\s?({unit_pattern}))?(?![\w])")
    return re.sub(pattern, spoken, text)
