from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from vitinsql.train.config import SftConfig, load_sft_config
from vitinsql.train.data import filter_by_length, read_jsonl
from vitinsql.train.loader import forget_rope_deltas

REPO = Path(__file__).resolve().parents[1]


def test_shipped_config_loads() -> None:
    cfg = load_sft_config(REPO / "configs" / "sft.yaml")
    assert cfg.max_seq_length == 3072
    assert cfg.lora.r == 16
    assert cfg.hub_repo is None


def test_config_rejects_unknown_key() -> None:
    with pytest.raises(ValidationError):
        SftConfig(max_seq_lenght=2048)  # typo must fail


def test_config_rejects_non_positive_length() -> None:
    with pytest.raises(ValidationError):
        SftConfig(max_seq_length=0)


def test_filter_drops_instead_of_truncating() -> None:
    sizes = (5, 10, 11, 50)
    rows = [
        {"id": i, "messages": [{"role": "user", "content": "x" * n}]}
        for i, n in enumerate(sizes)
    ]
    kept, stats = filter_by_length(rows, lambda m: len(m[0]["content"]), max_seq_length=10)
    assert [r["id"] for r in kept] == [0, 1]
    assert (stats.total, stats.kept, stats.dropped) == (4, 2, 2)
    assert all(len(r["messages"][0]["content"]) <= 10 for r in kept)  # untouched, not cut


def test_read_jsonl_skips_blank_lines(tmp_path: Path) -> None:
    p = tmp_path / "a.jsonl"
    p.write_text(json.dumps({"a": 1}) + "\n\n" + json.dumps({"a": 2}) + "\n", encoding="utf-8")
    assert read_jsonl(p) == [{"a": 1}, {"a": 2}]


def test_forget_rope_deltas_clears_only_the_owner() -> None:
    class Module:
        def __init__(self, children: tuple = ()) -> None:
            self.children, self.hooks = children, []

        def modules(self) -> list:
            return [self, *self.children]

        def register_forward_pre_hook(self, hook) -> None:
            self.hooks.append(hook)

    inner = Module()
    inner.rope_deltas = "one offset per prompt of the last generate batch"
    outer = Module((inner,))
    assert forget_rope_deltas(outer) == 1
    assert outer.hooks == []
    inner.hooks[0](inner, ())
    assert inner.rope_deltas is None
