"""Claves de API en el Administrador de credenciales de Windows. Nunca en archivos, registros ni el cerebro.

Fuera de Windows (pruebas) se guardan solo en memoria mientras dura el proceso."""
from __future__ import annotations

import re
import sys

TARGET_PREFIX = "AGRO/"


class CredentialError(RuntimeError):
    """No se pudo leer o guardar la clave."""


class _Memory:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def read(self, target: str) -> str | None:
        return self.values.get(target)

    def write(self, target: str, secret: str) -> None:
        self.values[target] = secret

    def delete(self, target: str) -> None:
        self.values.pop(target, None)


class _Windows:
    """CredReadW, CredWriteW y CredDeleteW de advapi32, credenciales genéricas del usuario."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR),
                        ("UserName", wintypes.LPWSTR)]

        self.ctypes, self.CREDENTIAL = ctypes, CREDENTIAL
        self.advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        pointer = ctypes.POINTER(CREDENTIAL)
        for function, result, arguments in (
                (self.advapi.CredReadW, wintypes.BOOL, (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                                        ctypes.POINTER(pointer))),
                (self.advapi.CredWriteW, wintypes.BOOL, (pointer, wintypes.DWORD)),
                (self.advapi.CredDeleteW, wintypes.BOOL, (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)),
                (self.advapi.CredFree, None, (ctypes.c_void_p,))):
            function.restype, function.argtypes = result, arguments

    def read(self, target: str) -> str | None:
        pointer = self.ctypes.POINTER(self.CREDENTIAL)()
        if not self.advapi.CredReadW(target, 1, 0, self.ctypes.byref(pointer)):
            return None
        try:
            blob = pointer.contents
            if not blob.CredentialBlobSize or not blob.CredentialBlob:
                return None
            return self.ctypes.string_at(blob.CredentialBlob, blob.CredentialBlobSize).decode("utf-16-le")
        finally:
            self.advapi.CredFree(pointer)

    def write(self, target: str, secret: str) -> None:
        data = secret.encode("utf-16-le")
        buffer = self.ctypes.create_string_buffer(data, len(data))
        credential = self.CREDENTIAL(Type=1, TargetName=target, CredentialBlobSize=len(data),
                                     CredentialBlob=self.ctypes.cast(buffer, self.ctypes.POINTER(self.ctypes.c_char)),
                                     Persist=2, UserName="AGRO")   # 1 genérica, 2 persiste en el equipo local
        try:
            if not self.advapi.CredWriteW(self.ctypes.byref(credential), 0):
                raise CredentialError(f"Windows no guardó la clave (error {self.ctypes.get_last_error()}).")
        finally:
            self.ctypes.memset(buffer, 0, len(data))     # la copia en memoria no se queda con la clave

    def delete(self, target: str) -> None:
        self.advapi.CredDeleteW(target, 1, 0)


_backend = _Windows() if sys.platform == "win32" else _Memory()
PROVIDER, CONNECTOR = "proveedor", "conector"
PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}")


def target(kind: str, *parts: str) -> str:
    """Nombre en el Administrador de credenciales: AGRO/<espacio>/<partes>. Cada espacio va aparte, así un
    proveedor nunca puede leer la clave de un conector aunque elija un nombre parecido."""
    if kind not in (PROVIDER, CONNECTOR) or not parts or not all(PART.fullmatch(part) for part in parts):
        raise CredentialError("Nombre de credencial no válido.")
    return TARGET_PREFIX + "/".join((kind, *parts))


def read(kind: str, *parts: str, legacy: str = "") -> str | None:
    """Lee la clave. Si solo existe con el nombre antiguo (antes de separar espacios), la traslada."""
    name = target(kind, *parts)
    value = _backend.read(name)
    if value is None and legacy:
        value = _backend.read(TARGET_PREFIX + legacy)
        if value is not None:
            _backend.write(name, value)
            _backend.delete(TARGET_PREFIX + legacy)
    return value


def write(kind: str, *parts: str, secret: str) -> None:
    if not secret.strip():
        raise CredentialError("La clave está vacía.")
    _backend.write(target(kind, *parts), secret.strip())


def delete(kind: str, *parts: str, legacy: str = "") -> None:
    _backend.delete(target(kind, *parts))
    if legacy:
        _backend.delete(TARGET_PREFIX + legacy)
