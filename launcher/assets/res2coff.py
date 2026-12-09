"""Convierte un archivo .res de Windows en un objeto COFF x86-64 con su sección .rsrc,
para enlazar icono y versión con la cadena GNU (ld no acepta .res directamente)."""
from __future__ import annotations

import struct
import sys
from collections import defaultdict
from pathlib import Path

ALIGN = 8
ADDR32NB = 0x0003
SECTION_FLAGS = 0x40000040  # datos inicializados, lectura


def align(value: int, step: int = 4) -> int:
    return value + (-value % step)


def read_id(blob: bytes, at: int) -> tuple[int | str, int]:
    (first,) = struct.unpack_from("<H", blob, at)
    if first == 0xFFFF:
        return struct.unpack_from("<H", blob, at + 2)[0], at + 4
    end = at
    while struct.unpack_from("<H", blob, end)[0]:
        end += 2
    return blob[at:end].decode("utf-16-le"), end + 2


def read_res(blob: bytes) -> list[tuple[int, int, int, bytes]]:
    resources, at = [], 0
    while at < len(blob):
        data_size, header_size = struct.unpack_from("<II", blob, at)
        kind, cursor = read_id(blob, at + 8)
        name, cursor = read_id(blob, cursor)
        cursor = align(cursor)
        _version, _flags, language = struct.unpack_from("<IHH", blob, cursor)
        data = blob[at + header_size: at + header_size + data_size]
        if data_size:
            if not isinstance(kind, int) or not isinstance(name, int):
                raise SystemExit("Solo se admiten recursos con identificador numérico.")
            resources.append((kind, name, language, data))
        at = align(at + header_size + data_size)
    return resources


def build_section(resources: list[tuple[int, int, int, bytes]]) -> tuple[bytes, list[int]]:
    tree: dict[int, dict[int, dict[int, bytes]]] = defaultdict(lambda: defaultdict(dict))
    for kind, name, language, data in resources:
        tree[kind][name][language] = data

    def directory(count: int) -> bytes:
        return struct.pack("<IIHHHH", 0, 0, 0, 0, 0, count)

    # Primera pasada: tamaños para conocer los desplazamientos.
    level1 = 16 + 8 * len(tree)
    level2 = sum(16 + 8 * len(names) for names in tree.values())
    level3 = sum(16 + 8 * len(langs) for names in tree.values() for langs in names.values())
    entries_at = level1 + level2 + level3
    leaf_count = sum(len(langs) for names in tree.values() for langs in names.values())
    data_at = align(entries_at + 16 * leaf_count, ALIGN)

    out = bytearray(directory(len(tree)))
    next_dir = level1
    second, third, leaves, blobs, relocations = bytearray(), bytearray(), bytearray(), bytearray(), []
    next_third = level1 + level2
    next_leaf = entries_at
    for kind in sorted(tree):
        out += struct.pack("<II", kind, 0x80000000 | next_dir)
        names = tree[kind]
        second += directory(len(names))
        next_dir += 16 + 8 * len(names)
        for name in sorted(names):
            second += struct.pack("<II", name, 0x80000000 | next_third)
            langs = names[name]
            third += directory(len(langs))
            next_third += 16 + 8 * len(langs)
            for language in sorted(langs):
                third += struct.pack("<II", language, next_leaf)
                data = langs[language]
                offset = data_at + len(blobs)
                relocations.append(next_leaf)
                leaves += struct.pack("<IIII", offset, len(data), 0, 0)
                next_leaf += 16
                blobs += data + b"\0" * (-len(data) % ALIGN)
    section = bytes(out + second + third + leaves)
    section += b"\0" * (data_at - len(section)) + bytes(blobs)
    return section, relocations


def coff(section: bytes, relocations: list[int]) -> bytes:
    header_size, section_header_size = 20, 40
    raw_at = header_size + section_header_size
    relocations_at = raw_at + len(section)
    symbols_at = relocations_at + 10 * len(relocations)
    header = struct.pack("<HHIIIHH", 0x8664, 1, 0, symbols_at, 2, 0, 0)
    section_header = struct.pack("<8sIIIIIIHHI", b".rsrc", 0, 0, len(section), raw_at, relocations_at, 0,
                                 len(relocations), 0, SECTION_FLAGS)
    relocation_table = b"".join(struct.pack("<IIH", at, 0, ADDR32NB) for at in relocations)
    symbol = struct.pack("<8sIhHBB", b".rsrc", 0, 1, 0, 3, 1)
    auxiliary = struct.pack("<IHHIHB3s", len(section), len(relocations), 0, 0, 0, 0, b"")
    return header + section_header + section + relocation_table + symbol + auxiliary + struct.pack("<I", 4)


def main() -> None:
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    section, relocations = build_section(read_res(source.read_bytes()))
    target.write_bytes(coff(section, relocations))
    print(f"{target.name}: {len(relocations)} recursos, sección de {len(section)} bytes")


if __name__ == "__main__":
    main()
