"""Rehace los iconos de `agro.res` a partir de `agro.ico` y conserva el resto (datos de versión).

Uso: python assets/ico2res.py assets/agro.ico assets/agro.res   y luego   python assets/res2coff.py ...
Sirve donde no hay `zig rc`: escribe el formato .res de Microsoft a mano (cabeceras de 32 bytes alineadas)."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

RT_ICON, RT_GROUP_ICON = 3, 14
LANGUAGE = 0x0409


def entries(data: bytes) -> list[tuple[bytes, bytes]]:
    """(cabecera, datos) de cada recurso del .res, en orden."""
    found, at = [], 0
    while at < len(data):
        size, header_size = struct.unpack_from("<II", data, at)
        found.append((data[at:at + header_size], data[at + header_size:at + header_size + size]))
        at = (at + header_size + size + 3) & ~3
    return found


def resource(kind: int, ident: int, flags: int, payload: bytes) -> bytes:
    header = struct.pack("<IIHHHHIHHII", len(payload), 32, 0xFFFF, kind, 0xFFFF, ident, 0, flags, LANGUAGE, 0, 0)
    padding = b"\0" * ((4 - len(payload) % 4) % 4)
    return header + payload + padding


def resource_type(header: bytes) -> int:
    return struct.unpack_from("<H", header, 10)[0] if header[8:10] == b"\xff\xff" else -1


def main(icon_path: str, res_path: str) -> None:
    icon = Path(icon_path).read_bytes()
    _, kind, count = struct.unpack_from("<HHH", icon, 0)
    if kind != 1:
        raise SystemExit("No es un .ico")
    images, group = [], struct.pack("<HHH", 0, 1, count)
    for index in range(count):
        width, height, colors, _, planes, bits, size, offset = struct.unpack_from("<BBBBHHII", icon, 6 + index * 16)
        images.append(resource(RT_ICON, index + 1, 0x1010, icon[offset:offset + size]))
        group += struct.pack("<BBBBHHIH", width, height, colors, 0, planes, bits, size, index + 1)
    old = entries(Path(res_path).read_bytes())
    kept = [header + payload + b"\0" * ((4 - len(payload) % 4) % 4) for header, payload in old[1:]
            if resource_type(header) not in (RT_ICON, RT_GROUP_ICON)]
    empty = old[0][0] + old[0][1]
    Path(res_path).write_bytes(empty + b"".join(images) + resource(RT_GROUP_ICON, 1, 0x1030, group) + b"".join(kept))
    print(f"{count} iconos escritos en {res_path}; conservados {len(kept)} recursos más.")


if __name__ == "__main__":
    main(*sys.argv[1:3])
