"""The GRPO reward: does the model's SQL return the same answer as the gold SQL?

GRPO samples several answers to one question and pushes the model toward the better ones, so the
reward only has to rank them. It uses the same grader as the evaluation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from vitinsql.eval.grader import ErrorType, GradeResult, grade
from vitinsql.prompts import extract_sql

CORRECT = 1.0
RUNS = 0.1  # runs without error but gives another answer: a little better than broken SQL
BROKEN = 0.0  # no SQL, bad syntax, unknown table/column, timeout

_RUNS_BUT_WRONG = {ErrorType.WRONG_RESULT, ErrorType.EMPTY_OUTPUT}


def reward_from_grade(result: GradeResult) -> float | None:
    """Reward of one graded answer; None (ignored by TRL) when the gold SQL itself failed."""
    if result.correct:
        return CORRECT
    if result.error_type is ErrorType.GOLD_ERROR:
        return None
    return RUNS if result.error_type in _RUNS_BUT_WRONG else BROKEN


def make_sql_reward(
    db_root: str | Path, timeout_s: float = 3.0
) -> Callable[..., list[float | None]]:
    """A reward function for TRL's `GRPOTrainer`.

    TRL passes the dataset columns as keyword lists, so the dataset needs `db_id` and `gold_sql`.
    Prompts must be plain strings (already rendered), which makes the completions strings too.
    """
    root = Path(db_root)

    def sql_reward(
        completions: list[str], db_id: list[str], gold_sql: list[str], **_: Any
    ) -> list[float | None]:
        return [
            reward_from_grade(
                grade(extract_sql(text), gold, root / db / f"{db}.sqlite", timeout_s=timeout_s)
            )
            for text, db, gold in zip(completions, db_id, gold_sql, strict=True)
        ]

    return sql_reward
