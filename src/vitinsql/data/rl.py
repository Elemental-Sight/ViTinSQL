"""Pick the train questions GRPO may use (`data/processed/train_rl.jsonl`).

The reward compares results, so a question is only useful if a wrong query is unlikely to give the
gold result by luck. When gold returns nothing, only NULLs or a single 0, almost any wrong filter
does too: those questions would reward mistakes and are left out.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vitinsql.db import execute_sql
from vitinsql.eval.hf_predictor import prompt_only
from vitinsql.train.data import read_jsonl

_KEEP = ("id", "db_id", "sql_class", "question_vi", "gold_sql")


def is_guessable(rows: list[tuple[Any, ...]]) -> bool:
    """True if a wrong query could easily return the same thing: no rows, or only 0 / NULL."""
    return all(value in (0, None) for row in rows for value in row)


def build_rl(
    train: str | Path, db_root: str | Path, out: str | Path, max_db_mb: float = 50.0
) -> dict[str, int]:
    """Write the prompt-only GRPO set and return the counts of kept and dropped questions."""
    if "dev" in Path(train).name or "test" in Path(train).name:
        raise ValueError(f"{train}: eval data must never be used for training")
    stats = {"total": 0, "kept": 0, "guessable": 0, "gold_error": 0, "big_db": 0, "duplicate": 0}
    seen: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for row in read_jsonl(train):
        stats["total"] += 1
        db = Path(db_root) / row["db_id"] / f"{row['db_id']}.sqlite"
        key = (row["db_id"], row["question_vi"])
        if key in seen:
            stats["duplicate"] += 1
            continue
        seen.add(key)
        if not db.exists():
            raise FileNotFoundError(db)
        if db.stat().st_size > max_db_mb * 1e6:  # would make the Kaggle upload huge
            stats["big_db"] += 1
            continue
        gold = execute_sql(db, row["gold_sql"])
        if not gold.ok:
            stats["gold_error"] += 1
        elif is_guessable(gold.rows):
            stats["guessable"] += 1
        else:
            kept.append({k: row[k] for k in _KEEP} | {"messages": prompt_only(row["messages"])})
    stats["kept"] = len(kept)
    Path(out).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8"
    )
    return stats
