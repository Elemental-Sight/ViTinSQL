"""Give training SQL one consistent style, without ever changing what it returns.

Spider's gold SQL mixes `select`/`SELECT`, double spaces (`Age  =  32`) and trailing `;`.
A small model learns more cleanly from one style. `sqlglot` re-prints the query; the new text is
accepted only if it returns exactly the same rows as the original on the real database.
"""

from __future__ import annotations

from pathlib import Path

import sqlglot

from vitinsql.db import execute_sql
from vitinsql.eval.compare import has_order_by, results_match

_MAX_ROWS = 100_000


def normalize_sql(sql: str) -> str | None:
    """Re-print `sql` in sqlglot's canonical SQLite style, or None if it cannot be parsed."""
    try:
        return sqlglot.transpile(sql, read="sqlite", write="sqlite")[0]
    except sqlglot.errors.SqlglotError:
        return None


def normalize_verified(sql: str, db_path: str | Path, timeout_s: float = 5.0) -> tuple[str, str]:
    """Return `(sql_to_use, status)`.

    `status` is `unchanged` (already canonical), `normalized` (rewritten and verified), or
    `kept_original` (the rewrite failed to parse or returned different rows).
    """
    candidate = normalize_sql(sql)
    if candidate is None:
        return sql, "kept_original"
    if candidate == sql.strip():
        return sql.strip(), "unchanged"
    original = execute_sql(db_path, sql, timeout_s=timeout_s, max_rows=_MAX_ROWS)
    rewritten = execute_sql(db_path, candidate, timeout_s=timeout_s, max_rows=_MAX_ROWS)
    if (
        original.ok
        and rewritten.ok
        and results_match(rewritten.rows, original.rows, ordered=has_order_by(sql))
    ):
        return candidate, "normalized"
    return sql, "kept_original"
