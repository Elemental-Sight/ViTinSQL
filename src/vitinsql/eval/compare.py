"""Compare the rows returned by a predicted SQL and by the gold SQL.

Execution Accuracy (EX) asks: "does the predicted query return the same answer as the gold
query?" It does NOT ask whether the SQL text is the same, because many different queries are
correct. Rules used here:

* Column *names* are ignored (`SELECT name AS n` equals `SELECT name`), but column *order* and
  the number of columns matter, because each row is compared as a tuple.
* Row order is ignored (rows are compared as a multiset, so duplicates still count), unless the
  gold SQL has an `ORDER BY`, in which case the order must match too.
* Numbers are compared by value (`1` equals `1.0`), rounded to 6 decimals to absorb float noise.
* `NULL` only equals `NULL`.

Note: Spider's official script compares rows as sets and tries column permutations; this grader is
slightly stricter (duplicates and column order count). Gold-vs-gold still scores 100%.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

import sqlglot

_FLOAT_DIGITS = 6
_ORDER_BY_RE = re.compile(r"\border\s+by\b", re.IGNORECASE)

Row = tuple[Any, ...]


def normalize_cell(value: Any) -> Any:
    """Make one cell comparable: numbers become rounded floats, everything else is unchanged."""
    if value is None:
        return None
    if isinstance(value, (bool, int, float)):
        return round(float(value), _FLOAT_DIGITS)
    return value


def normalize_rows(rows: Sequence[Sequence[Any]]) -> list[Row]:
    return [tuple(normalize_cell(c) for c in row) for row in rows]


def has_order_by(sql: str) -> bool:
    """True if the outermost query of `sql` has an `ORDER BY` (so row order is meaningful)."""
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError:
        # Unparseable gold SQL: fall back to a text search (may over-detect in subqueries).
        return bool(_ORDER_BY_RE.search(sql))
    return tree is not None and tree.args.get("order") is not None


def results_match(
    pred_rows: Sequence[Sequence[Any]],
    gold_rows: Sequence[Sequence[Any]],
    ordered: bool,
) -> bool:
    """Compare two result sets under the rules in the module docstring."""
    pred, gold = normalize_rows(pred_rows), normalize_rows(gold_rows)
    if ordered:
        return pred == gold
    return Counter(pred) == Counter(gold)
