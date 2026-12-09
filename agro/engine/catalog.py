"""Descripción de un modelo GGUF: sus fragmentos y el tamaño de cada grupo de tensores."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .gguf import read_header

MIB = 1024 ** 2
SHARD = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$")
EXPERT_MARK = "_exps."
NGRAM_TABLE = "per_layer_token_embd"


class CatalogError(ValueError):
    """Falta un archivo del modelo."""


@dataclass(frozen=True)
class Model:
    name: str
    architecture: str
    shards: tuple[Path, ...]
    trunk_mib: int          # siempre en la GPU
    experts_mib: int        # repartibles entre GPU y RAM
    ngram_table_mib: int    # RAM o disco
    expert_layers: int


_described: dict[tuple[str, int, int], Model] = {}


def describe_model(first_shard: Path) -> Model:
    """Tamaños del modelo, leídos de sus cabeceras. Se recuerdan mientras el archivo no cambie."""
    info = first_shard.stat()
    key = (str(first_shard), info.st_mtime_ns, info.st_size)
    if key not in _described:
        if len(_described) > 16:
            _described.clear()
        _described[key] = _describe(first_shard)
    return _described[key]


def _describe(first_shard: Path) -> Model:
    headers = [read_header(shard) for shard in find_shards(first_shard)]
    metadata = headers[0].metadata
    sizes: Counter[str] = Counter()
    layers: set[str] = set()
    for tensor in (tensor for header in headers for tensor in header.tensors):
        group = classify(tensor.name)
        sizes[group] += tensor.size_bytes
        if group == "experts":
            layers.add(tensor.name.split(".")[1])
    return Model(
        name=str(metadata.get("general.name", first_shard.stem)),
        architecture=str(metadata.get("general.architecture", "")),
        shards=tuple(header.path for header in headers),
        trunk_mib=round(sizes["trunk"] / MIB),
        experts_mib=round(sizes["experts"] / MIB),
        ngram_table_mib=round(sizes["ngram_table"] / MIB),
        expert_layers=len(layers),
    )


def find_shards(first_shard: Path) -> tuple[Path, ...]:
    """Todos los fragmentos de un modelo partido. Si falta alguno, dice cuál."""
    match = SHARD.search(first_shard.name)
    if not match:
        return (first_shard,)
    total = match.group(2)
    shards = tuple(first_shard.with_name(SHARD.sub(f"-{number:05d}-of-{total}.gguf", first_shard.name))
                   for number in range(1, int(total) + 1))
    missing = [shard.name for shard in shards if not shard.is_file()]
    if missing:
        raise CatalogError("Faltan archivos del modelo: " + ", ".join(missing))
    return shards


def classify(tensor_name: str) -> str:
    if NGRAM_TABLE in tensor_name:
        return "ngram_table"
    return "experts" if EXPERT_MARK in tensor_name else "trunk"
