"""Tests for the grader, report and `vitinsql eval` (no GPU, API key or downloaded data)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from vitinsql.cli import app
from vitinsql.eval import (
    ErrorType,
    Sample,
    gold_predictor,
    grade,
    has_order_by,
    load_samples,
    results_match,
    run_eval,
)

FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


@pytest.fixture()
def db_root(tmp_path: Path) -> Path:
    """Build `<root>/mini_company/mini_company.sqlite` from the committed SQL script."""
    folder = tmp_path / "dbs" / "mini_company"
    folder.mkdir(parents=True)
    conn = sqlite3.connect(folder / "mini_company.sqlite")
    conn.executescript((FIXTURES / "mini_company.sql").read_text(encoding="utf-8"))
    conn.commit()
    conn.close()
    return tmp_path / "dbs"


@pytest.fixture()
def db(db_root: Path) -> Path:
    return db_root / "mini_company" / "mini_company.sqlite"


# --- compare -----------------------------------------------------------------------------------


def test_unordered_comparison_ignores_row_order_but_counts_duplicates() -> None:
    assert results_match([(1,), (2,)], [(2,), (1,)], ordered=False)
    assert not results_match([(1,), (1,), (2,)], [(1,), (2,)], ordered=False)


def test_ordered_comparison_respects_order() -> None:
    assert not results_match([(1,), (2,)], [(2,), (1,)], ordered=True)
    assert results_match([(2,), (1,)], [(2,), (1,)], ordered=True)


def test_numbers_compared_by_value_and_null_only_equals_null() -> None:
    assert results_match([(1,)], [(1.0,)], ordered=False)
    assert results_match([(0.1 + 0.2,)], [(0.3,)], ordered=False)
    assert results_match([(None,)], [(None,)], ordered=False)
    assert not results_match([(None,)], [(0,)], ordered=False)


def test_column_count_must_match() -> None:
    assert not results_match([(1, 2)], [(1,)], ordered=False)
    assert not results_match([(1, 2)], [(1,)], ordered=False, column_order_matters=False)


def test_column_order_ignored_only_when_asked() -> None:
    gold = [("Hà Nội", 3), ("Huế", 1)]
    swapped = [(1, "Huế"), (3, "Hà Nội")]
    assert not results_match(swapped, gold, ordered=False)  # strict default (data checks)
    assert results_match(swapped, gold, ordered=False, column_order_matters=False)
    # Ordered: the row order must still match after reordering the columns.
    assert results_match([(3, "Hà Nội"), (1, "Huế")], gold, ordered=True,
                         column_order_matters=False)
    assert not results_match(swapped, gold, ordered=True, column_order_matters=False)


def test_column_reordering_must_keep_rows_together() -> None:
    # Each column alone matches a gold column, but the rows are paired differently.
    gold = [(1, "a"), (2, "b")]
    assert not results_match([("b", 1), ("a", 2)], gold, ordered=False,
                             column_order_matters=False)
    # Two columns with the same values: backtracking must try the other assignment.
    gold = [(1, 1, "x"), (2, 2, "y")]
    assert results_match([("x", 1, 1), ("y", 2, 2)], gold, ordered=False,
                         column_order_matters=False)
    # Duplicate rows still count.
    assert not results_match([(1, "a"), (1, "a")], [("a", 1)], ordered=False,
                             column_order_matters=False)


def test_grader_ignores_column_order(tmp_path: Path) -> None:
    db = tmp_path / "c.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE k (city TEXT)")
        con.executemany("INSERT INTO k VALUES (?)", [("A",), ("A",), ("B",)])
    gold = "SELECT city, COUNT(*) FROM k GROUP BY city"
    assert grade("SELECT COUNT(*), city FROM k GROUP BY city", gold, db).correct
    assert not grade("SELECT COUNT(*), COUNT(*) FROM k GROUP BY city", gold, db).correct


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT a FROM t ORDER BY a", True),
        ("SELECT a FROM t ORDER BY a DESC LIMIT 3", True),
        ("SELECT a FROM t", False),
        ("SELECT a FROM (SELECT a FROM t ORDER BY a)", False),  # inner order does not count
        ("SELECT a FROM t UNION SELECT a FROM u ORDER BY a", True),
    ],
)
def test_has_order_by(sql: str, expected: bool) -> None:
    assert has_order_by(sql) is expected


# --- grade -------------------------------------------------------------------------------------


GOLD = "SELECT name FROM employee WHERE salary > 1400"


def test_same_sql_is_correct(db: Path) -> None:
    assert grade(GOLD, GOLD, db).correct


def test_different_sql_same_answer_is_correct(db: Path) -> None:
    pred = "SELECT e.name AS ten FROM employee AS e WHERE e.salary >= 1500 ORDER BY e.id DESC"
    assert grade(pred, GOLD, db).correct  # alias and row order do not matter


def test_row_order_matters_when_gold_has_order_by(db: Path) -> None:
    gold = "SELECT name FROM employee ORDER BY hired"
    pred = "SELECT name FROM employee ORDER BY hired DESC"
    res = grade(pred, gold, db)
    assert not res.correct
    assert res.error_type == ErrorType.WRONG_RESULT


@pytest.mark.parametrize(
    ("pred", "expected"),
    [
        (None, ErrorType.FORMAT_ERROR),
        ("   ", ErrorType.FORMAT_ERROR),
        ("SELEC name FROM employee", ErrorType.SYNTAX_ERROR),
        ("SELECT name FROM nhan_vien", ErrorType.NO_SUCH_TABLE),
        ("SELECT luong FROM employee", ErrorType.NO_SUCH_COLUMN),
        ("SELECT name FROM employee WHERE salary > 99999", ErrorType.EMPTY_OUTPUT),
        ("SELECT name FROM employee WHERE salary > 1000", ErrorType.WRONG_RESULT),
        ("INSERT INTO department VALUES (9, 'x', 'y')", ErrorType.OTHER_ERROR),
    ],
)
def test_error_types(db: Path, pred: str | None, expected: ErrorType) -> None:
    res = grade(pred, GOLD, db)
    assert not res.correct
    assert res.error_type == expected


def test_timeout_is_classified(db: Path) -> None:
    pred = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"
    res = grade(pred, GOLD, db, timeout_s=0.3)
    assert res.error_type == ErrorType.TIMEOUT


def test_broken_gold_is_reported_as_gold_error(db: Path) -> None:
    res = grade("SELECT 1", "SELECT * FROM does_not_exist", db)
    assert not res.correct
    assert res.error_type == ErrorType.GOLD_ERROR


# --- dataset + quick eval (the 20 fixed samples) -----------------------------------------------


def test_load_samples_prefers_vietnamese_and_can_exclude_methods() -> None:
    samples = load_samples(FIXTURES / "quick_eval.json")
    assert len(samples) == 20
    assert samples[0].question == "Có bao nhiêu nhân viên?"
    no_gpt = load_samples(FIXTURES / "quick_eval.json", exclude_translation_methods=["gpt"])
    assert 0 < len(no_gpt) < 20
    assert all(s.translation_method != "gpt" for s in no_gpt)


def test_quick_eval_gold_model_scores_100_percent(db_root: Path) -> None:
    """The CI quick eval: a fake model answering with the gold SQL must get EX = 100%."""
    samples = load_samples(FIXTURES / "quick_eval.json")
    report = run_eval(samples, gold_predictor, db_root, model="gold")
    assert report.n == 20
    assert report.ex == 1.0
    assert report.error_counts() == {}


def test_report_breakdowns_and_errors(db_root: Path) -> None:
    samples = load_samples(FIXTURES / "quick_eval.json")[:4]

    def half_wrong(s: Sample) -> str | None:
        return s.gold_sql if s.id in {"mini-001", "mini-002"} else "SELECT name FROM nhan_vien"

    report = run_eval(samples, half_wrong, db_root, model="half")
    assert (report.n, report.n_correct) == (4, 2)
    assert report.ex == 0.5
    assert report.error_counts() == {"no_such_table": 2}
    assert report.breakdown("sql_class")["AGG_ONLY"] == (3, 1)
    md = report.to_markdown()
    assert "EX = 50.0% (2/4)" in md
    assert "no_such_table" in md


# --- CLI ---------------------------------------------------------------------------------------


def test_cli_eval_gold_and_writes_json(db_root: Path, tmp_path: Path) -> None:
    out = tmp_path / "res" / "gold.json"
    result = runner.invoke(
        app,
        [
            "eval",
            "--model", "gold",
            "--samples", str(FIXTURES / "quick_eval.json"),
            "--db-root", str(db_root),
            "--exclude-method", "gpt",
            "--out", str(out),
        ],
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "EX = 100.0%" in result.output
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["ex"] == 1.0
    assert data["n"] == len(data["results"]) < 20


def test_cli_eval_rejects_unknown_model(db_root: Path) -> None:
    result = runner.invoke(
        app,
        [
            "eval",
            "--model", "deepseek:flash",
            "--samples", str(FIXTURES / "quick_eval.json"),
            "--db-root", str(db_root),
        ],
    )  # fmt: skip
    assert result.exit_code == 2
