"""Lector de cabeceras GGUF."""
import struct
from pathlib import Path

import pytest
from builders import text, write_gguf

from agro.engine import gguf
from agro.engine.gguf import GgufError, read_header

TENSORS = [("blk.0.ffn_up_exps.weight", 64), ("output.weight", 96)]


def test_reads_metadata_and_skips_long_arrays(tmp_path: Path) -> None:
    header = read_header(write_gguf(tmp_path / "demo.gguf", TENSORS))
    assert header.metadata["general.name"] == "demo"
    assert header.metadata["demo.block_count"] == 2
    assert header.metadata["tokenizer.tokens"] is None


def test_tensor_sizes_come_from_offsets(tmp_path: Path) -> None:
    header = read_header(write_gguf(tmp_path / "demo.gguf", TENSORS))
    assert {tensor.name: tensor.size_bytes for tensor in header.tensors} == dict(TENSORS)


def test_rejects_files_that_are_not_gguf(tmp_path: Path) -> None:
    fake = tmp_path / "fake.gguf"
    fake.write_bytes(b"NOPE" + b"\0" * 64)
    with pytest.raises(GgufError):
        read_header(fake)


def test_rejects_truncated_header(tmp_path: Path) -> None:
    whole = write_gguf(tmp_path / "demo.gguf", TENSORS).read_bytes()
    cut = tmp_path / "cut.gguf"
    cut.write_bytes(whole[:60])
    with pytest.raises(GgufError):
        read_header(cut)


def _header(tensors: int, metadata: bytes, count: int, entries: bytes = b"") -> bytes:
    return b"GGUF" + struct.pack("<IQQ", 3, tensors, count) + metadata + entries


@pytest.mark.parametrize("content", [
    _header(0, text("x") + struct.pack("<I", 8) + struct.pack("<Q", 2 ** 60), 1),              # texto gigante
    _header(2 ** 40, b"", 0),                                                                  # millones de tensores
    _header(0, text("general.alignment") + struct.pack("<II", 4, 0), 1),                     # alineación 0
    _header(1, b"", 0, text("t") + struct.pack("<I", 4096)),                                 # rango absurdo
    _header(0, text("x") + struct.pack("<I", 9) + (struct.pack("<IQ", 9, 1) * 10) + struct.pack("<IQ", 4, 1)
            + b"\0" * 4, 1),                                                                  # listas anidadas
])
def test_hostile_headers_are_refused_cleanly(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "malo.gguf"
    path.write_bytes(content + b"\0" * 64)
    with pytest.raises(gguf.GgufError):
        gguf.read_header(path)


def test_a_file_without_tensors_is_read(tmp_path: Path) -> None:
    path = tmp_path / "vacio.gguf"
    path.write_bytes(_header(0, b"", 0) + b"\0" * 32)
    assert gguf.read_header(path).tensors == ()
