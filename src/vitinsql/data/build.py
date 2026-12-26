"""Build the `train` and `dev_in_domain` splits from ViSpider + the Spider databases.

Steps per split: load ViSpider JSON -> drop unusable samples (clean.py) -> (train only) restyle
the gold SQL (normalize.py) -> attach the chat messages used for SFT/eval prompts -> write files.
Afterwards the splits are checked for `db_id` leakage. Everything is deterministic: file order is
kept and there is no randomness.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from vitinsql.data.clean import clean_samples
from vitinsql.data.config import DataConfig
from vitinsql.data.leakage import assert_no_db_leakage
from vitinsql.data.normalize import normalize_verified
from vitinsql.db import load_schema, serialize_schema
from vitinsql.eval.dataset import Sample, load_samples
from vitinsql.prompts import build_messages


def _build_split(
    name: str,
    samples: Sequence[Sample],
    cfg: DataConfig,
    is_train: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    drop_empty = cfg.drop_empty_train if is_train else cfg.drop_empty_dev
    kept, clean = clean_samples(
        samples,
        cfg.db_root,
        exclude_methods=cfg.exclude_translation_methods,
        drop_empty=drop_empty,
        timeout_s=cfg.timeout_s,
    )
    rows, norm_status = build_rows(kept, cfg, is_train)
    stats = {
        **clean.to_dict(),
        "n_dbs": len({r["db_id"] for r in rows}),
        "by_translation_method": dict(Counter(r["translation_method"] for r in rows)),
        "by_sql_class": dict(sorted(Counter(r["sql_class"] for r in rows).items())),
        "sql_status": dict(norm_status),
    }
    return rows, stats


def build_rows(
    samples: Sequence[Sample], cfg: DataConfig, is_train: bool
) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Processed rows (prompt messages, restyled SQL) of samples that are already clean."""
    schema_cache: dict[str, str] = {}
    rows: list[dict[str, Any]] = []
    norm_status: Counter[str] = Counter()
    for s in samples:
        db_path = s.db_path(cfg.db_root)
        sql, status = s.gold_sql, "original"
        if is_train and cfg.normalize_sql:
            sql, status = normalize_verified(s.gold_sql, db_path, cfg.timeout_s)
        norm_status[status] += 1
        if s.db_id not in schema_cache:
            schema_cache[s.db_id] = serialize_schema(load_schema(db_path), cfg.sample_rows)
        rows.append(
            {
                "id": s.id,
                "db_id": s.db_id,
                "question_vi": s.question,
                "gold_sql": sql,
                "original_sql": s.gold_sql,
                "sql_status": status,
                "sql_class": s.sql_class,
                "translation_method": s.translation_method,
                # Train rows include the assistant answer; eval rows hold the prompt only.
                "messages": build_messages(
                    schema_cache[s.db_id], s.question, answer_sql=sql if is_train else None
                ),
            }
        )
    return rows, norm_status


def build_dataset(cfg: DataConfig, limit: int | None = None) -> dict[str, Any]:
    """Build both splits, write them under `cfg.output_dir`, and return the statistics."""
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = [
        ("train", "vispider_train.json", True),
        ("dev_in_domain", "vispider_dev.json", False),
    ]
    splits: dict[str, list[dict[str, Any]]] = {}
    stats: dict[str, Any] = {"splits": {}}
    for name, filename, is_train in plan:
        samples = load_samples(Path(cfg.vispider_dir) / filename)
        if limit is not None:
            samples = samples[:limit]
        rows, split_stats = _build_split(name, samples, cfg, is_train)
        splits[name] = rows
        stats["splits"][name] = split_stats

    assert_no_db_leakage(
        {"train": (r["db_id"] for r in splits["train"])},
        {"dev_in_domain": (r["db_id"] for r in splits["dev_in_domain"])},
    )
    stats["leakage_check"] = "passed"

    for name, rows in splits.items():
        with (out / f"{name}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    _save_hf(splits, out / "hf")
    (out / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return stats


def _save_hf(splits: dict[str, list[dict[str, Any]]], path: Path) -> None:
    from datasets import Dataset, DatasetDict  # imported here: it is slow to import

    DatasetDict({name: Dataset.from_list(rows) for name, rows in splits.items()}).save_to_disk(
        str(path)
    )


def stats_markdown(stats: dict[str, Any]) -> str:
    """Render the statistics as Markdown tables for `docs/data.md`."""
    lines: list[str] = []
    for name, s in stats["splits"].items():
        lines += [f"### {name}", "", f"- loaded: {s['loaded']}", f"- kept: {s['kept']}"]
        lines.append(f"- databases: {s['n_dbs']}")
        if s["dropped"]:
            lines += ["", "| Dropped because | count |", "|---|---:|"]
            lines += [f"| {k} | {v} |" for k, v in sorted(s["dropped"].items())]
        lines += ["", "| translation_method | kept |", "|---|---:|"]
        lines += [f"| {k} | {v} |" for k, v in sorted(s["by_translation_method"].items())]
        lines += ["", "| sql_class | kept |", "|---|---:|"]
        lines += [f"| {k} | {v} |" for k, v in s["by_sql_class"].items()]
        status = ", ".join(f"{k} {v}" for k, v in sorted(s["sql_status"].items()))
        lines += ["", f"SQL style: {status}", ""]
    lines.append(f"Leakage check (no `db_id` in both train and eval): {stats['leakage_check']}")
    return "\n".join(lines)
