"""Grade one predicted SQL against the gold SQL by executing both on the same database."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from vitinsql.db import execute_sql
from vitinsql.eval.compare import has_order_by, results_match

# Grading must see (almost) every row, otherwise two different long results could look equal.
_GRADE_MAX_ROWS = 100_000


class ErrorType(StrEnum):
    """Why a prediction was marked wrong. Values are stable strings used in reports."""

    FORMAT_ERROR = "format_error"  # no SQL could be extracted from the model output
    SYNTAX_ERROR = "syntax_error"
    NO_SUCH_TABLE = "no_such_table"
    NO_SUCH_COLUMN = "no_such_column"
    TIMEOUT = "timeout"
    OTHER_ERROR = "other_error"  # any other execution failure
    EMPTY_OUTPUT = "empty_output"  # ran fine, returned no rows, but gold returns rows
    WRONG_RESULT = "wrong_result"  # ran fine, returned a different answer
    GOLD_ERROR = "gold_error"  # the gold SQL itself failed: a data problem, not the model's


_EXEC_ERRORS = {
    "syntax_error": ErrorType.SYNTAX_ERROR,
    "no_such_table": ErrorType.NO_SUCH_TABLE,
    "no_such_column": ErrorType.NO_SUCH_COLUMN,
    "timeout": ErrorType.TIMEOUT,
}


@dataclass(frozen=True)
class GradeResult:
    correct: bool
    error_type: ErrorType | None = None
    error_message: str | None = None


def grade(
    pred_sql: str | None,
    gold_sql: str,
    db_path: str | Path,
    timeout_s: float = 5.0,
) -> GradeResult:
    """Return whether `pred_sql` gives the same answer as `gold_sql` on `db_path`."""
    if pred_sql is None or not pred_sql.strip():
        return GradeResult(False, ErrorType.FORMAT_ERROR, "no SQL in model output")

    gold = execute_sql(db_path, gold_sql, timeout_s=timeout_s, max_rows=_GRADE_MAX_ROWS)
    if not gold.ok:
        return GradeResult(False, ErrorType.GOLD_ERROR, gold.error_message)

    pred = execute_sql(db_path, pred_sql, timeout_s=timeout_s, max_rows=_GRADE_MAX_ROWS)
    if not pred.ok:
        kind = _EXEC_ERRORS.get(pred.error_type or "", ErrorType.OTHER_ERROR)
        return GradeResult(False, kind, pred.error_message)

    if results_match(pred.rows, gold.rows, ordered=has_order_by(gold_sql),
                     column_order_matters=False):
        return GradeResult(True)
    if not pred.rows and gold.rows:
        return GradeResult(False, ErrorType.EMPTY_OUTPUT)
    return GradeResult(False, ErrorType.WRONG_RESULT)
