"""Números en palabras, en español de España: 1234 → «mil doscientos treinta y cuatro»."""
from __future__ import annotations

UNITS = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
         "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno",
         "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho",
         "veintinueve"]
TENS = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
HUNDREDS = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos",
            7: "setecientos", 8: "ochocientos", 9: "novecientos"}
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]


def words(number: int) -> str:
    if number < 0:
        return "menos " + words(-number)
    if number < 30:
        return UNITS[number]
    if number < 100:
        tens, unit = divmod(number, 10)
        return TENS[tens] + (f" y {UNITS[unit]}" if unit else "")
    if number < 1000:
        hundreds, rest = divmod(number, 100)
        if number == 100:
            return "cien"
        return HUNDREDS[hundreds] + (f" {words(rest)}" if rest else "")
    if number < 1_000_000:
        thousands, rest = divmod(number, 1000)
        head = "mil" if thousands == 1 else f"{_apocope(words(thousands))} mil"
        return head + (f" {words(rest)}" if rest else "")
    if number < 1_000_000_000_000:
        millions, rest = divmod(number, 1_000_000)
        head = "un millón" if millions == 1 else f"{_apocope(words(millions))} millones"
        return head + (f" {words(rest)}" if rest else "")
    return " ".join(UNITS[int(digit)] for digit in str(number))   # cifras enormes: dígito a dígito


def _apocope(text: str) -> str:
    """«veintiuno mil» → «veintiún mil», «treinta y uno millones» → «treinta y un millones»."""
    if text.endswith("veintiuno"):
        return text[:-len("veintiuno")] + "veintiún"
    if text.endswith("uno"):
        return text[:-len("uno")] + "un"
    return text
