"""Rehace los datos de versión (VERSIONINFO) de `agro.res` y conserva el resto (iconos).

Uso: python assets/version2res.py assets/agro.res   y luego   python assets/res2coff.py assets/agro.res assets/agro_res.o
Sirve donde no hay `zig rc`, como ico2res.py. Los textos salen de STRINGS y la versión de VERSION."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

from ico2res import entries, resource, resource_type

RT_VERSION = 16
VERSION = (1, 0, 0, 0)
LANGUAGE, CODEPAGE = 0x0C0A, 1200          # español, Unicode
STRINGS = {"CompanyName": "Metaharness", "FileDescription": "AGRO · Metaharness", "FileVersion": "1.0.0",
           "InternalName": "AGRO", "LegalCopyright": "MIT · pabloagrafojo-dev", "OriginalFilename": "AGRO.exe",
           "ProductName": "Metaharness", "ProductVersion": "1.0.0"}


def _pad(data: bytes) -> bytes:
    return data + b"\0" * ((4 - len(data) % 4) % 4)


def _block(key: str, value: bytes = b"", children: bytes = b"", text: bool = False, value_length: int = 0) -> bytes:
    """Un nodo de VS_VERSIONINFO: longitud, longitud del valor, tipo (1 texto, 0 binario), clave, valor e hijos."""
    head = _pad(struct.pack("<HHH", 0, value_length, 1 if text else 0) + (key + "\0").encode("utf-16-le"))
    body = _pad(head + value) + children
    return struct.pack("<H", len(body)) + body[2:]


def version_info() -> bytes:
    major, minor, patch, build = VERSION
    fixed = struct.pack("<13I", 0xFEEF04BD, 0x00010000, (major << 16) | minor, (patch << 16) | build,
                        (major << 16) | minor, (patch << 16) | build, 0x3F, 0, 0x40004, 0x1, 0, 0, 0)
    strings = b"".join(_pad(_block(key, (value + "\0").encode("utf-16-le"), text=True, value_length=len(value) + 1))
                       for key, value in STRINGS.items())
    table = _block(f"{LANGUAGE:04X}{CODEPAGE:04X}", children=strings, text=True)
    string_info = _block("StringFileInfo", children=_pad(table), text=True)
    translation = _block("Translation", struct.pack("<HH", LANGUAGE, CODEPAGE), value_length=4)
    var_info = _block("VarFileInfo", children=_pad(translation), text=True)
    return _block("VS_VERSION_INFO", fixed, _pad(string_info) + var_info, value_length=len(fixed))


def main(res_path: str) -> None:
    old = entries(Path(res_path).read_bytes())
    kept = [header + payload + b"\0" * ((4 - len(payload) % 4) % 4) for header, payload in old[1:]
            if resource_type(header) != RT_VERSION]
    empty = old[0][0] + old[0][1]
    Path(res_path).write_bytes(empty + b"".join(kept) + resource(RT_VERSION, 1, 0x30, version_info()))
    print(f"Datos de versión {'.'.join(map(str, VERSION))} escritos en {res_path}; conservados {len(kept)} recursos.")


if __name__ == "__main__":
    main(sys.argv[1])
