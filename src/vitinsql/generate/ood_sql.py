"""Build `test_ood` candidates from hand-written SQL templates (no LLM involved).

Why this way: the gold SQL must be right. Instead of asking a model to write SQL and hoping it is
correct, every gold query here comes from a template written by hand for one custom database, so it
is correct by construction. A model may later rephrase the Vietnamese question, but it never writes
the answer.

A template has:
- `sql`: the gold query with `{slot}` holes, e.g. `WHERE thanh_pho = {city}`;
- `question`: a plain Vietnamese question with the same holes (usable as-is, no LLM needed);
- `slots`: where each hole gets its values: a `table.column` (distinct values in the database),
  `sql:SELECT ...` (values from a query), or a list of values / `(sql_value, display)` pairs;
- `tie_key` (for ordered queries): a query `SELECT key ... ORDER BY key`. The grader compares rows
  in order when the gold SQL has ORDER BY, so any tie that makes the order or the cut not unique
  drops the instance: with `LIMIT k`, a repeated key among the first k+1 rows; without a LIMIT,
  any repeated key.
- `symmetric`: the two slots of a set operation can be swapped without changing the question
  ("A and B" = "B and A"), so a swapped filling is not a new item.

Each instance is executed; it is kept only if it runs, returns at least one row, returns at most
`max_rows` rows (so a person can check it) and passes the tie check.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from vitinsql.db import execute_sql

SlotSource = str | Sequence[Any]
_SLOT = re.compile(r"\{(\w+)\}")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_LIMIT = re.compile(r"LIMIT\s+(\d+)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Template:
    """One hand-written gold query with its Vietnamese question."""

    tid: str
    sql_class: str
    sql: str
    question: str
    slots: dict[str, SlotSource] = field(default_factory=dict)
    tie_key: str | None = None
    symmetric: bool = False


@dataclass(frozen=True)
class Candidate:
    """One instantiated template that passed every check."""

    id: str
    db_id: str
    template_id: str
    sql_class: str
    gold_sql: str
    question_vi: str
    slots: dict[str, Any]
    slot_text: dict[str, str]  # how each slot value is written in the question
    n_rows: int
    preview: list[list[Any]]
    translation_method: str = "template"


def sql_literal(value: Any) -> str:
    """Write a Python value as a SQLite literal (strings quoted, quotes doubled)."""
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return str(value)


def display(value: Any) -> str:
    """How a value reads in a Vietnamese question: 1.000.000 for big integers, dd/mm/yyyy dates."""
    if isinstance(value, int) and abs(value) >= 10000:
        return f"{value:,}".replace(",", ".")
    if isinstance(value, str) and _ISO_DATE.fullmatch(value):
        y, m, d = value.split("-")
        return f"{d}/{m}/{y}"
    return str(value)


def _values(db: Path, source: SlotSource) -> list[tuple[Any, str]]:
    """All (sql_value, display_text) choices for one slot, in a stable order."""
    if isinstance(source, str):
        if source.startswith("sql:"):
            query = source[4:]
        else:
            table, col = source.split(".")
            query = f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL ORDER BY {col}"
        res = execute_sql(db, query, max_rows=10000)
        if not res.ok:
            raise ValueError(f"slot source failed on {db.name}: {source}: {res.error_message}")
        return [(r[0], display(r[0])) for r in res.rows]
    return [(i[0], i[1]) if isinstance(i, tuple) else (i, display(i)) for i in source]


def _assignments(
    db: Path, tpl: Template, rng: random.Random, per_template: int
) -> list[dict[str, tuple[Any, str]]]:
    """Up to `per_template` distinct slot fillings; slots sharing a source get different values."""
    if not tpl.slots:
        return [{}]
    choices = {name: _values(db, src) for name, src in tpl.slots.items()}
    seen: set[tuple[Any, ...]] = set()
    result: list[dict[str, tuple[Any, str]]] = []
    for _ in range(per_template * 20):
        if len(result) >= per_template:
            break
        pick: dict[str, tuple[Any, str]] = {}
        used: dict[str, set[Any]] = {}
        for name, src in tpl.slots.items():
            key = repr(src)
            pool = [c for c in choices[name] if c[0] not in used.get(key, set())]
            if not pool:
                break
            pick[name] = rng.choice(pool)
            used.setdefault(key, set()).add(pick[name][0])
        if len(pick) != len(tpl.slots):
            continue
        values = [pick[n][0] for n in sorted(pick)]
        sig = tuple(sorted(values, key=repr)) if tpl.symmetric else tuple(values)
        if sig not in seen:
            seen.add(sig)
            result.append(pick)
    return result


def _fill(text: str, pick: dict[str, tuple[Any, str]], as_sql: bool) -> str:
    return _SLOT.sub(lambda m: sql_literal(pick[m.group(1)][0]) if as_sql else pick[m.group(1)][1],
                     text)


def _has_tie(db: Path, tie_key: str, k: int) -> bool:
    """True when a key repeats among the first k+1 ordered rows (inside the top k or at its cut)."""
    res = execute_sql(db, f"SELECT * FROM ({tie_key}) LIMIT {k + 1}")
    if not res.ok:
        raise ValueError(f"tie check failed on {db.name}: {res.error_message}")
    keys = [r[0] for r in res.rows]
    return len(keys) != len(set(keys))


def _has_repeated_key(db: Path, tie_key: str) -> bool:
    """True when the ordering key repeats, so a full ORDER BY has more than one right order."""
    res = execute_sql(db, tie_key, max_rows=10000)
    if not res.ok:
        raise ValueError(f"tie check failed on {db.name}: {res.error_message}")
    keys = [r[0] for r in res.rows]
    return len(keys) != len(set(keys))


def instantiate(
    db_id: str,
    db: Path,
    templates: Sequence[Template],
    seed: int = 0,
    per_template: int = 3,
    max_rows: int = 30,
) -> tuple[list[Candidate], dict[str, int]]:
    """Fill and run every template of one database. Returns the kept candidates and drop counts."""
    rng = random.Random(f"{seed}-{db_id}")
    kept: list[Candidate] = []
    dropped = {"error": 0, "empty": 0, "too_many_rows": 0, "tie": 0}
    for tpl in templates:
        for pick in _assignments(db, tpl, rng, per_template):
            sql = _fill(tpl.sql, pick, as_sql=True)
            res = execute_sql(db, sql, max_rows=max_rows)
            if not res.ok:
                dropped["error"] += 1
                continue
            if not res.rows or all(v is None for row in res.rows for v in row):
                dropped["empty"] += 1
                continue
            if res.truncated:
                dropped["too_many_rows"] += 1
                continue
            if tpl.tie_key is not None:
                key_sql = _fill(tpl.tie_key, pick, as_sql=True)
                limit = _LIMIT.search(sql)
                tied = (_has_tie(db, key_sql, int(limit.group(1))) if limit
                        else _has_repeated_key(db, key_sql))
                if tied:
                    dropped["tie"] += 1
                    continue
            kept.append(
                Candidate(
                    id=f"ood-{db_id}-{len(kept) + 1:03d}",
                    db_id=db_id,
                    template_id=tpl.tid,
                    sql_class=tpl.sql_class,
                    gold_sql=sql,
                    question_vi=_fill(tpl.question, pick, as_sql=False),
                    slots={n: v[0] for n, v in pick.items()},
                    slot_text={n: v[1] for n, v in pick.items()},
                    n_rows=len(res.rows),
                    preview=[list(r) for r in res.rows[:5]],
                )
            )
    return kept, dropped


def build_ood_sql(
    db_root: str | Path,
    out: str | Path,
    seed: int = 0,
    per_template: int = 3,
    max_rows: int = 30,
) -> dict[str, Any]:
    """Instantiate the templates of every custom database and write them as JSONL to `out`."""
    from vitinsql.generate.ood_templates import TEMPLATES

    root = Path(db_root)
    rows: list[Candidate] = []
    stats: dict[str, Any] = {"by_db": {}, "dropped": {}}
    for db_id, templates in TEMPLATES.items():
        db = root / db_id / f"{db_id}.sqlite"
        if not db.exists():
            raise FileNotFoundError(f"{db} is missing: run `vitinsql data custom-dbs` first")
        kept, dropped = instantiate(db_id, db, templates, seed, per_template, max_rows)
        rows += kept
        stats["by_db"][db_id] = len(kept)
        stats["dropped"][db_id] = dropped
    by_class: dict[str, int] = {}
    for c in rows:
        by_class[c.sql_class] = by_class.get(c.sql_class, 0) + 1
    stats["by_sql_class"] = dict(sorted(by_class.items()))
    stats["total"] = len(rows)
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for c in rows:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return stats
