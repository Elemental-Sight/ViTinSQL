"""Safe, read-only SQL execution against a SQLite file.

Why this exists: a model can produce any text, including broken SQL, SQL that never ends, or SQL
that tries to write. The grader and the RL reward must survive all of that. So:

* the database is opened read-only (`mode=ro` plus `PRAGMA query_only`), so no write can succeed;
* a time limit stops runaway queries (SQLite calls our progress handler every few thousand
  virtual-machine steps, and we abort once the deadline passes);
* every failure is returned as data (`ExecResult`), never raised.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# How often (in SQLite virtual-machine instructions) the time limit is checked.
_PROGRESS_STEPS = 1000


@dataclass(frozen=True)
class ExecResult:
    """Outcome of running one SQL statement.

    `error_type` is one of: `syntax_error`, `no_such_table`, `no_such_column`, `timeout`,
    `readonly_violation`, `db_error`, `other`. It is `None` when `ok` is true.
    """

    ok: bool
    rows: list[tuple[Any, ...]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    error_type: str | None = None
    error_message: str | None = None
    elapsed_ms: float = 0.0
    truncated: bool = False  # True when more than `max_rows` rows existed and we cut them


def _classify(exc: Exception, timed_out: bool) -> str:
    """Map a Python/SQLite exception to a short, stable error category."""
    if timed_out:
        return "timeout"
    msg = str(exc).lower()
    if "no such table" in msg:
        return "no_such_table"
    if "no such column" in msg:
        return "no_such_column"
    if "readonly" in msg or "read-only" in msg or "read only" in msg:
        return "readonly_violation"
    if "syntax error" in msg or "incomplete input" in msg or "one statement at a time" in msg:
        return "syntax_error"
    if "unable to open" in msg or "not a database" in msg or "disk i/o" in msg:
        return "db_error"
    return "other"


def connect_readonly(db_path: str | Path) -> sqlite3.Connection:
    """Open `db_path` read-only. Raises `sqlite3.Error` if the file cannot be opened."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    # Spider/BIRD contain some non-UTF-8 text; never crash on it.
    conn.text_factory = lambda raw: raw.decode("utf-8", errors="replace")
    conn.execute("PRAGMA query_only = ON")
    return conn


def execute_sql(
    db_path: str | Path,
    sql: str,
    timeout_s: float = 5.0,
    max_rows: int = 1000,
) -> ExecResult:
    """Run one SQL statement read-only and return a structured result. Never raises."""
    start = time.perf_counter()
    deadline = start + timeout_s
    timed_out = False

    def _stop_when_late() -> int:
        nonlocal timed_out
        if time.perf_counter() > deadline:
            timed_out = True
            return 1  # non-zero tells SQLite to abort the running statement
        return 0

    conn: sqlite3.Connection | None = None
    try:
        conn = connect_readonly(db_path)
        conn.set_progress_handler(_stop_when_late, _PROGRESS_STEPS)
        cursor = conn.execute(sql)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        fetched = cursor.fetchmany(max_rows + 1)
        truncated = len(fetched) > max_rows
        rows = [tuple(r) for r in fetched[:max_rows]]
        return ExecResult(
            ok=True,
            rows=rows,
            columns=columns,
            elapsed_ms=(time.perf_counter() - start) * 1000,
            truncated=truncated,
        )
    except Exception as exc:  # noqa: BLE001 - by design nothing may escape this function
        return ExecResult(
            ok=False,
            error_type=_classify(exc, timed_out),
            error_message=str(exc),
            elapsed_ms=(time.perf_counter() - start) * 1000,
        )
    finally:
        if conn is not None:
            conn.close()
