"""Drop samples that cannot be used, and count why.

A sample is dropped when:
* its `translation_method` is excluded (for example `gpt`, per the license decisions);
* its gold SQL fails or times out (the data is broken, not the model);
* its gold SQL returns no rows (only if `drop_empty`): an empty answer cannot tell a right query
  from a wrong one, and gives a model nothing to be rewarded or checked against.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from vitinsql.db import execute_sql
from vitinsql.eval.dataset import Sample


@dataclass
class CleanStats:
    loaded: int = 0
    kept: int = 0
    dropped: Counter[str] = field(default_factory=Counter)  # reason -> count

    def to_dict(self) -> dict:
        return {"loaded": self.loaded, "kept": self.kept, "dropped": dict(self.dropped)}


def clean_samples(
    samples: Sequence[Sample],
    db_root: str | Path,
    exclude_methods: Collection[str] = (),
    drop_empty: bool = True,
    timeout_s: float = 5.0,
) -> tuple[list[Sample], CleanStats]:
    """Return the usable samples and how many were dropped for each reason."""
    excluded = set(exclude_methods)
    stats = CleanStats(loaded=len(samples))
    kept: list[Sample] = []
    for s in samples:
        if s.translation_method in excluded:
            stats.dropped[f"excluded_method:{s.translation_method}"] += 1
            continue
        res = execute_sql(s.db_path(db_root), s.gold_sql, timeout_s=timeout_s, max_rows=1)
        if not res.ok:
            stats.dropped[f"gold_error:{res.error_type}"] += 1
        elif drop_empty and not res.rows:
            stats.dropped["empty_result"] += 1
        else:
            kept.append(s)
    stats.kept = len(kept)
    return kept, stats
