"""Construye archivos GGUF mínimos para las pruebas."""
import struct
from pathlib import Path

STRING, UINT32, ARRAY = 8, 4, 9
VOCABULARY_SIZE = 100


def text(value: str) -> bytes:
    raw = value.encode()
    return struct.pack("<Q", len(raw)) + raw


def write_gguf(path: Path, tensors: list[tuple[str, int]]) -> Path:
    """Escribe un GGUF con los tensores dados como (nombre, bytes)."""
    vocabulary = b"".join(text(f"token{i}") for i in range(VOCABULARY_SIZE))
    metadata = (
        text("general.name") + struct.pack("<I", STRING) + text("demo")
        + text("demo.block_count") + struct.pack("<II", UINT32, 2)
        + text("tokenizer.tokens") + struct.pack("<IIQ", ARRAY, STRING, VOCABULARY_SIZE) + vocabulary
    )
    entries, offset = b"", 0
    for name, size in tensors:
        entries += text(name) + struct.pack("<IQ", 1, size) + struct.pack("<IQ", 0, offset)
        offset += size
    header = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), 3) + metadata + entries
    path.write_bytes(header + b"\0" * (-len(header) % 32) + b"\1" * offset)
    return path
