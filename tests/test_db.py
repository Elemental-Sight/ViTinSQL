"""Tests for the database layer (no GPU, no network, no downloaded data)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from vitinsql.db import execute_sql, load_schema, serialize_schema


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    """A tiny database: department (1) <- employee (n), plus a table with a composite PK."""
    path = tmp_path / "company.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE department (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE employee (
            id INTEGER PRIMARY KEY,
            name TEXT,
            salary REAL,
            dept_id INTEGER,
            FOREIGN KEY (dept_id) REFERENCES department(id)
        );
        CREATE TABLE shift (emp_id INTEGER, day TEXT, PRIMARY KEY (emp_id, day));
        INSERT INTO department VALUES (1, 'Kinh doanh'), (2, 'Kỹ thuật');
        INSERT INTO employee VALUES
            (1, 'An', 1000.5, 1), (2, 'Bình', 2000, 1), (3, 'Chi', NULL, 2),
            (4, 'Dũng', 1500, 2);
        """
    )
    conn.commit()
    conn.close()
    return path


# --- load_schema -------------------------------------------------------------------------------


def test_load_schema_tables_columns_keys(db_path: Path) -> None:
    schema = load_schema(db_path)
    assert [t.name for t in schema.tables] == ["department", "employee", "shift"]
    employee = schema.tables[1]
    assert [c.name for c in employee.columns] == ["id", "name", "salary", "dept_id"]
    assert employee.columns[2].type == "REAL"
    assert employee.primary_key == ["id"]
    assert [(f.column, f.ref_table, f.ref_column) for f in employee.foreign_keys] == [
        ("dept_id", "department", "id")
    ]
    assert schema.tables[0].columns[1].not_null is True
    assert schema.tables[2].primary_key == ["emp_id", "day"]


# --- serialize_schema --------------------------------------------------------------------------


def test_serialize_is_stable(db_path: Path) -> None:
    first = serialize_schema(load_schema(db_path))
    second = serialize_schema(load_schema(db_path))
    assert first == second


def test_serialize_contains_create_and_samples(db_path: Path) -> None:
    text = serialize_schema(load_schema(db_path), sample_rows=2)
    assert 'CREATE TABLE "employee"' in text
    assert 'FOREIGN KEY ("dept_id") REFERENCES "department" ("id")' in text
    assert 'PRIMARY KEY ("emp_id", "day")' in text
    assert "2 rows from employee:" in text
    assert "Bình" in text  # Vietnamese text survives
    assert "Dũng" not in text  # only 2 sample rows per table


def test_serialize_without_samples(db_path: Path) -> None:
    text = serialize_schema(load_schema(db_path), sample_rows=0)
    assert "rows from" not in text
    assert "CREATE TABLE" in text


def test_serialize_marks_null_and_truncates_long_text(tmp_path: Path) -> None:
    path = tmp_path / "x.sqlite"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (a TEXT, b TEXT)")
    conn.execute("INSERT INTO t VALUES (NULL, ?)", ("x" * 500,))
    conn.commit()
    conn.close()
    text = serialize_schema(load_schema(path))
    assert "NULL" in text
    assert "x" * 100 not in text
    assert "..." in text


# --- execute_sql -------------------------------------------------------------------------------


def test_execute_ok(db_path: Path) -> None:
    res = execute_sql(db_path, "SELECT name FROM employee WHERE salary > 1200 ORDER BY id")
    assert res.ok
    assert res.columns == ["name"]
    assert res.rows == [("Bình",), ("Dũng",)]
    assert res.error_type is None
    assert res.elapsed_ms >= 0


def test_execute_join_group_by(db_path: Path) -> None:
    sql = (
        "SELECT d.name, COUNT(*) FROM employee e JOIN department d ON e.dept_id = d.id "
        "GROUP BY d.name ORDER BY d.name"
    )
    res = execute_sql(db_path, sql)
    assert res.ok
    assert res.rows == [("Kinh doanh", 2), ("Kỹ thuật", 2)]


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELEC name FROM employee", "syntax_error"),
        ("SELECT * FROM nhan_vien", "no_such_table"),
        ("SELECT luong FROM employee", "no_such_column"),
        ("SELECT 1; SELECT 2", "syntax_error"),
    ],
)
def test_execute_error_types(db_path: Path, sql: str, expected: str) -> None:
    res = execute_sql(db_path, sql)
    assert not res.ok
    assert res.error_type == expected
    assert res.error_message


def test_execute_rejects_writes(db_path: Path) -> None:
    res = execute_sql(db_path, "INSERT INTO department VALUES (9, 'Hack')")
    assert not res.ok
    assert res.error_type == "readonly_violation"
    # and the data really is unchanged
    assert execute_sql(db_path, "SELECT COUNT(*) FROM department").rows == [(2,)]


def test_execute_timeout(db_path: Path) -> None:
    sql = (
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
        "SELECT COUNT(*) FROM c"
    )
    res = execute_sql(db_path, sql, timeout_s=0.3)
    assert not res.ok
    assert res.error_type == "timeout"
    assert res.elapsed_ms < 5000


def test_execute_max_rows_truncates(db_path: Path) -> None:
    res = execute_sql(db_path, "SELECT * FROM employee", max_rows=3)
    assert res.ok
    assert len(res.rows) == 3
    assert res.truncated is True
    full = execute_sql(db_path, "SELECT * FROM employee", max_rows=10)
    assert full.truncated is False


def test_execute_missing_database_does_not_raise(tmp_path: Path) -> None:
    res = execute_sql(tmp_path / "nope.sqlite", "SELECT 1")
    assert not res.ok
    assert res.error_type == "db_error"
