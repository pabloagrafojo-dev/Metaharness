"""Descripción de modelos partidos en fragmentos."""
from pathlib import Path

import pytest
from builders import write_gguf

from agro.engine.catalog import CatalogError, describe_model

MIB = 1024 ** 2


def test_groups_tensors_across_shards(tmp_path: Path) -> None:
    first = write_gguf(tmp_path / "demo-00001-of-00002.gguf", [
        ("token_embd.weight", MIB), ("blk.0.ffn_up_exps.weight", 2 * MIB), ("blk.1.ffn_down_exps.weight", 2 * MIB)])
    write_gguf(tmp_path / "demo-00002-of-00002.gguf", [("per_layer_token_embd.weight", 3 * MIB)])
    model = describe_model(first)
    assert (model.trunk_mib, model.experts_mib, model.ngram_table_mib) == (1, 4, 3)
    assert model.expert_layers == 2
    assert len(model.shards) == 2


def test_names_the_missing_shard(tmp_path: Path) -> None:
    first = write_gguf(tmp_path / "demo-00001-of-00002.gguf", [("token_embd.weight", MIB)])
    with pytest.raises(CatalogError, match="demo-00002-of-00002.gguf"):
        describe_model(first)
