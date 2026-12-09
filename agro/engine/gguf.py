"""Lectura de cabeceras GGUF: metadatos y tamaño de cada tensor, sin cargar los pesos."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

MAGIC = b"GGUF"
STRING, ARRAY = 8, 9
SCALAR_FORMATS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f",
                  7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
DEFAULT_ALIGNMENT = 32
LONG_ARRAY = 64  # las listas largas (vocabulario) se saltan: no hacen falta para repartir memoria
# Límites de un archivo sano: uno manipulado no puede pedir memoria sin fin ni recursión infinita.
MAX_STRING_BYTES = 16 * 1024 * 1024
MAX_ENTRIES = 100_000
MAX_RANK = 8
MAX_DEPTH = 4
MAX_ALIGNMENT = 1 << 20


class GgufError(ValueError):
    """El archivo no es un GGUF válido o está incompleto."""


@dataclass(frozen=True)
class Tensor:
    name: str
    shape: tuple[int, ...]
    size_bytes: int


@dataclass(frozen=True)
class GgufHeader:
    path: Path
    metadata: dict[str, Any]
    tensors: tuple[Tensor, ...]


def read_header(path: Path) -> GgufHeader:
    """Lee metadatos y tensores de un archivo GGUF (un fragmento si el modelo está partido)."""
    file_size = path.stat().st_size
    with path.open("rb") as stream:
        if stream.read(4) != MAGIC:
            raise GgufError(f"{path.name} no empieza por la marca GGUF")
        _version, tensor_count, metadata_count = struct.unpack("<IQQ", _take(stream, 20))
        if tensor_count > MAX_ENTRIES or metadata_count > MAX_ENTRIES:
            raise GgufError("la cabecera declara demasiados tensores o metadatos")
        metadata = dict(_read_pair(stream) for _ in range(metadata_count))
        entries = [_read_tensor_entry(stream) for _ in range(tensor_count)]
        alignment = metadata.get("general.alignment", DEFAULT_ALIGNMENT)
        if not isinstance(alignment, int) or not 0 < alignment <= MAX_ALIGNMENT:
            raise GgufError(f"alineación no válida: {alignment!r}")
        data_start = _align(stream.tell(), alignment)
        if data_start > file_size:
            raise GgufError("cabecera más larga que el archivo")
    return GgufHeader(path, metadata, _with_sizes(entries, file_size - data_start))


def _take(stream: BinaryIO, count: int) -> bytes:
    chunk = stream.read(count)
    if len(chunk) != count:
        raise GgufError("cabecera truncada")
    return chunk


def _read_string(stream: BinaryIO) -> str:
    (length,) = struct.unpack("<Q", _take(stream, 8))
    if length > MAX_STRING_BYTES:
        raise GgufError(f"texto de {length} bytes en la cabecera: el archivo no es válido")
    return _take(stream, length).decode("utf-8", errors="replace")


def _read_scalar(stream: BinaryIO, kind: int) -> Any:
    if kind == STRING:
        return _read_string(stream)
    if kind not in SCALAR_FORMATS:
        raise GgufError(f"tipo de metadato desconocido: {kind}")
    layout = SCALAR_FORMATS[kind]
    return struct.unpack(layout, _take(stream, struct.calcsize(layout)))[0]


def _read_value(stream: BinaryIO, kind: int, depth: int = 0) -> Any:
    if kind != ARRAY:
        return _read_scalar(stream, kind)
    if depth >= MAX_DEPTH:
        raise GgufError("listas anidadas demasiado hondas")
    item_kind, count = struct.unpack("<IQ", _take(stream, 12))
    if count > LONG_ARRAY:
        _skip_array(stream, item_kind, count, depth + 1)
        return None
    return [_read_value(stream, item_kind, depth + 1) for _ in range(count)]


def _skip_array(stream: BinaryIO, item_kind: int, count: int, depth: int) -> None:
    if item_kind in SCALAR_FORMATS:
        target = stream.tell() + count * struct.calcsize(SCALAR_FORMATS[item_kind])
        if target > _size(stream):
            raise GgufError("lista más larga que el archivo")
        stream.seek(target)
        return
    if item_kind == STRING:      # vocabularios de 150 000+ tokens: se salta cada texto sin leerlo ni decodificarlo
        end = _size(stream)
        for _ in range(count):
            (length,) = struct.unpack("<Q", _take(stream, 8))
            if length > MAX_STRING_BYTES or stream.tell() + length > end:
                raise GgufError("texto de la cabecera más largo que el archivo")
            stream.seek(length, 1)
        return
    for _ in range(count):
        _read_value(stream, item_kind, depth)


def _size(stream: BinaryIO) -> int:
    here = stream.tell()
    end = stream.seek(0, 2)
    stream.seek(here)
    return end


def _read_pair(stream: BinaryIO) -> tuple[str, Any]:
    key = _read_string(stream)
    (kind,) = struct.unpack("<I", _take(stream, 4))
    return key, _read_value(stream, kind)


def _read_tensor_entry(stream: BinaryIO) -> tuple[str, tuple[int, ...], int]:
    name = _read_string(stream)
    (rank,) = struct.unpack("<I", _take(stream, 4))
    if rank > MAX_RANK:
        raise GgufError(f"tensor {name} con {rank} dimensiones")
    shape = struct.unpack(f"<{rank}Q", _take(stream, 8 * rank))
    _quantization, offset = struct.unpack("<IQ", _take(stream, 12))
    return name, shape, offset


def _align(position: int, alignment: int) -> int:
    return position + (-position % alignment)


def _with_sizes(entries: list[tuple[str, tuple[int, ...], int]], data_bytes: int) -> tuple[Tensor, ...]:
    """El tamaño de cada tensor es la distancia hasta el siguiente dentro de la zona de datos."""
    if not entries:
        return ()
    ordered = sorted(entries, key=lambda entry: entry[2])
    next_offsets = [entry[2] for entry in ordered[1:]] + [data_bytes]
    sizes = {entry[0]: following - entry[2] for entry, following in zip(ordered, next_offsets, strict=True)}
    if any(size < 0 for size in sizes.values()):
        raise GgufError("un tensor empieza fuera de la zona de datos")
    return tuple(Tensor(name, shape, sizes[name]) for name, shape, _ in entries)
