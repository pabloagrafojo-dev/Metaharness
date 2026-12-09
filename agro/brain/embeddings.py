"""Vectores locales sin dependencias: n-gramas de caracteres en un espacio de 512 dimensiones.

Captan parecido de palabras y raíces en cualquier idioma (servidor, servidores, servir). Si se configura
un modelo de embeddings, se sustituye este módulo sin cambiar el resto del cerebro."""
from __future__ import annotations

import math
import re
import unicodedata
import zlib
from array import array

DIMENSIONS = 512
WORD = re.compile(r"[a-z0-9]+")


def embed(text: str) -> array:
    vector = array("f", bytes(4 * DIMENSIONS))
    for word in WORD.findall(_plain(text)):
        padded = f" {word} "
        for size in (3, 4):
            for start in range(len(padded) - size + 1):
                vector[zlib.crc32(padded[start:start + size].encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return array("f", (value / norm for value in vector))


def cosine(first: array, second: array) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))


def sparse(vector: array) -> list[tuple[int, float]]:
    """Posiciones con valor de un vector. Una consulta corta toca pocas, y así se compara mucho más rápido."""
    return [(position, value) for position, value in enumerate(vector) if value]


def sparse_cosine(query: list[tuple[int, float]], other: array) -> float:
    return sum(value * other[position] for position, value in query)


def to_bytes(vector: array) -> bytes:
    return vector.tobytes()


def from_bytes(raw: bytes) -> array:
    vector = array("f")
    vector.frombytes(raw)
    return vector


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
