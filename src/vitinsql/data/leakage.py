"""Guard against train/eval leakage: no database may appear in both a train and an eval split.

If the same database is in both, a model can memorise its tables during training and look good
on questions it has effectively seen. Splits are therefore separated by `db_id`, not by sample.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping


class LeakageError(AssertionError):
    """Raised when a `db_id` appears in both a train split and an eval split."""


def assert_no_db_leakage(
    train_splits: Mapping[str, Iterable[str]],
    eval_splits: Mapping[str, Iterable[str]],
) -> None:
    """Each mapping is `split name -> db_ids`. Raises `LeakageError` listing every overlap."""
    train_dbs = {name: set(ids) for name, ids in train_splits.items()}
    problems = []
    for eval_name, ids in eval_splits.items():
        eval_dbs = set(ids)
        for train_name, tdbs in train_dbs.items():
            overlap = sorted(tdbs & eval_dbs)
            if overlap:
                problems.append(f"{train_name} and {eval_name} share db_id: {overlap}")
    if problems:
        raise LeakageError("; ".join(problems))
