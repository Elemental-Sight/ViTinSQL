"""Load evaluation samples from Spider-style JSON files (Spider, ViSpider, ViBIRD)."""

from __future__ import annotations

import json
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Sample:
    """One question with its gold SQL and the database it is asked on."""

    id: str
    db_id: str
    question: str
    gold_sql: str
    sql_class: str | None = None
    translation_method: str | None = None

    def db_path(self, db_root: str | Path) -> Path:
        """Spider layout: `<db_root>/<db_id>/<db_id>.sqlite`."""
        return Path(db_root) / self.db_id / f"{self.db_id}.sqlite"


def load_samples(
    path: str | Path,
    exclude_translation_methods: Collection[str] = (),
) -> list[Sample]:
    """Read a JSON list of samples.

    The Vietnamese question (`question_vi`) is used when present, else `question`. Samples whose
    `translation_method` is in `exclude_translation_methods` are dropped (for example `gpt`, which
    the project license decisions exclude).
    """
    file = Path(path)
    raw = json.loads(file.read_text(encoding="utf-8"))
    excluded = set(exclude_translation_methods)
    samples: list[Sample] = []
    for i, item in enumerate(raw):
        method = item.get("translation_method")
        if method in excluded:
            continue
        samples.append(
            Sample(
                id=str(item.get("id") or f"{file.stem}-{i:05d}"),
                db_id=item["db_id"],
                question=item.get("question_vi") or item["question"],
                gold_sql=item["query"],
                sql_class=item.get("sql_class"),
                translation_method=method,
            )
        )
    return samples


def load_processed_samples(path: str | Path) -> list[Sample]:
    """Read a processed JSONL (`data/processed/*.jsonl`, one sample per line, key `gold_sql`)."""
    samples: list[Sample] = []
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            samples.append(
                Sample(
                    id=str(item["id"]),
                    db_id=item["db_id"],
                    question=item["question_vi"],
                    gold_sql=item["gold_sql"],
                    sql_class=item.get("sql_class"),
                    translation_method=item.get("translation_method"),
                )
            )
    return samples
