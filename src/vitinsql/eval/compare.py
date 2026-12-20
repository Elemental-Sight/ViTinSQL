"""Compare the rows returned by a predicted SQL and by the gold SQL.

Execution Accuracy (EX) asks: "does the predicted query return the same answer as the gold
query?" It does NOT ask whether the SQL text is the same, because many different queries are
correct. Rules used here:

* Column *names* are ignored (`SELECT name AS n` equals `SELECT name`). The number of columns
  must match. Column *order* is ignored when grading (`column_order_matters=False`, used by the
  grader, like Spider's official script): `SELECT city, COUNT(*)` equals `SELECT COUNT(*), city`
  if some reordering of the predicted columns gives the gold rows. Data checks keep the strict
  default.
* Row order is ignored (rows are compared as a multiset, so duplicates still count), unless the
  gold SQL has an `ORDER BY`, in which case the order must match too.
* Numbers are compared by value (`1` equals `1.0`), rounded to 6 decimals to absorb float noise.
* `NULL` only equals `NULL`.

Note: Spider's official script compares rows as sets; this grader is slightly stricter
(duplicate rows count). Gold-vs-gold still scores 100%. Until 2026-12-20 column order counted too.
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
    column_order_matters: bool = True,
) -> bool:
    """Compare two result sets under the rules in the module docstring."""
    pred, gold = normalize_rows(pred_rows), normalize_rows(gold_rows)
    if (pred == gold) if ordered else (Counter(pred) == Counter(gold)):
        return True
    if column_order_matters or len(pred) != len(gold) or not pred:
        return False
    width = len(gold[0])
    if width < 2 or any(len(r) != width for r in pred):
        return False
    return _column_permutation(pred, gold, ordered) is not None


def _column_permutation(pred: list[Row], gold: list[Row], ordered: bool) -> list[int] | None:
    """A reordering `perm` of pred's columns so that gold column j == pred column perm[j].

    Columns are matched by their values (as a sequence when row order counts, else as a
    multiset). Backtracking keeps it correct when several columns hold the same values; the
    caller still checks whole rows, since matching columns one by one is not enough.
    """
    def key(rows: list[Row], j: int) -> object:
        col = [r[j] for r in rows]
        return tuple(col) if ordered else Counter(col)

    width = len(gold[0])
    pred_keys = [key(pred, i) for i in range(width)]
    options = [[i for i in range(width) if pred_keys[i] == key(gold, j)] for j in range(width)]
    used: set[int] = set()
    perm: list[int] = []

    def search(j: int) -> list[int] | None:
        if j == width:
            candidate = list(perm)
            rows = [tuple(r[i] for i in candidate) for r in pred]
            ok = rows == gold if ordered else Counter(rows) == Counter(gold)
            return candidate if ok else None
        for i in options[j]:
            if i in used:
                continue
            used.add(i)
            perm.append(i)
            found = search(j + 1)
            perm.pop()
            used.discard(i)
            if found is not None:
                return found
        return None

    return search(0)
