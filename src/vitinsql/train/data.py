"""Load the SFT set and drop samples that do not fit the context window."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Takes the chat messages of one sample and returns its rendered length in tokens.
TokenCounter = Callable[[list[dict[str, str]]], int]


@dataclass(frozen=True)
class LengthFilterStats:
    total: int
    kept: int
    dropped: int
    max_seq_length: int


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def filter_by_length(
    rows: Iterable[dict[str, Any]],
    count_tokens: TokenCounter,
    max_seq_length: int,
) -> tuple[list[dict[str, Any]], LengthFilterStats]:
    """Keep rows whose full conversation fits in `max_seq_length`. Never truncates."""
    kept: list[dict[str, Any]] = []
    total = 0
    for row in rows:
        total += 1
        if count_tokens(row["messages"]) <= max_seq_length:
            kept.append(row)
    stats = LengthFilterStats(
        total=total, kept=len(kept), dropped=total - len(kept), max_seq_length=max_seq_length
    )
    return kept, stats


def hf_token_counter(tokenizer: Any) -> TokenCounter:
    """Token counter backed by a Hugging Face tokenizer's chat template (non-thinking)."""

    def count(messages: list[dict[str, str]]) -> int:
        text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=False, enable_thinking=False
        )
        return len(tokenizer(text, add_special_tokens=False)["input_ids"])

    return count
