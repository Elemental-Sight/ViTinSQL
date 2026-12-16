from __future__ import annotations

import sqlite3
from pathlib import Path

from vitinsql.custom_dbs import ban_hang, quan_an
from vitinsql.db import execute_sql, load_schema


def _dump(path: Path) -> list[str]:
    con = sqlite3.connect(path)
    try:
        return list(con.iterdump())
    finally:
        con.close()


def test_ban_hang_foreign_keys_are_valid(tmp_path: Path) -> None:
    db = ban_hang.build(tmp_path / "ban_hang.sqlite")
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()


def test_ban_hang_has_no_empty_table(tmp_path: Path) -> None:
    # Spider's empty tables made execution accuracy meaningless there; do not repeat that.
    db = ban_hang.build(tmp_path / "ban_hang.sqlite")
    schema = load_schema(db)
    assert {t.name for t in schema.tables} == {
        "khach_hang", "danh_muc", "san_pham", "don_hang", "chi_tiet_don_hang",
    }
    for t in schema.tables:
        res = execute_sql(db, f'SELECT COUNT(*) FROM "{t.name}"')
        assert res.ok and res.rows[0][0] > 0, t.name


def test_ban_hang_is_deterministic(tmp_path: Path) -> None:
    a = ban_hang.build(tmp_path / "a.sqlite", seed=1)
    b = ban_hang.build(tmp_path / "b.sqlite", seed=1)
    c = ban_hang.build(tmp_path / "c.sqlite", seed=2)
    assert _dump(a) == _dump(b)
    assert _dump(a) != _dump(c)


def test_ban_hang_some_customers_never_ordered(tmp_path: Path) -> None:
    db = ban_hang.build(tmp_path / "ban_hang.sqlite")
    res = execute_sql(
        db,
        "SELECT COUNT(*) FROM khach_hang "
        "WHERE ma_khach_hang NOT IN (SELECT ma_khach_hang FROM don_hang)",
    )
    assert res.ok and res.rows[0][0] > 0


def test_build_replaces_an_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "ban_hang.sqlite"
    ban_hang.build(target, seed=1)
    ban_hang.build(target, seed=1)  # would fail with "table already exists" if not replaced
    assert target.exists()


def test_quan_an_foreign_keys_are_valid(tmp_path: Path) -> None:
    db = quan_an.build(tmp_path / "quan_an.sqlite")
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()


def test_quan_an_has_no_empty_table(tmp_path: Path) -> None:
    db = quan_an.build(tmp_path / "quan_an.sqlite")
    schema = load_schema(db)
    assert {t.name for t in schema.tables} == {
        "chi_nhanh", "mon_an", "ban", "hoa_don", "chi_tiet_hoa_don",
    }
    for t in schema.tables:
        res = execute_sql(db, f'SELECT COUNT(*) FROM "{t.name}"')
        assert res.ok and res.rows[0][0] > 0, t.name


def test_quan_an_is_deterministic(tmp_path: Path) -> None:
    a = quan_an.build(tmp_path / "a.sqlite", seed=1)
    b = quan_an.build(tmp_path / "b.sqlite", seed=1)
    c = quan_an.build(tmp_path / "c.sqlite", seed=2)
    assert _dump(a) == _dump(b)
    assert _dump(a) != _dump(c)


def test_quan_an_some_dishes_never_sold(tmp_path: Path) -> None:
    db = quan_an.build(tmp_path / "quan_an.sqlite")
    res = execute_sql(
        db,
        "SELECT COUNT(*) FROM mon_an WHERE ma_mon NOT IN (SELECT ma_mon FROM chi_tiet_hoa_don)",
    )
    assert res.ok and res.rows[0][0] > 0
