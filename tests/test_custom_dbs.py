from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from vitinsql.custom_dbs import ban_hang, nhan_su, quan_an, thu_vien, truong_hoc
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


def test_nhan_su_foreign_keys_are_valid(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()


def test_nhan_su_has_no_empty_table(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    schema = load_schema(db)
    assert {t.name for t in schema.tables} == {"phong_ban", "chuc_vu", "nhan_vien", "nghi_phep"}
    for t in schema.tables:
        res = execute_sql(db, f'SELECT COUNT(*) FROM "{t.name}"')
        assert res.ok and res.rows[0][0] > 0, t.name


def test_nhan_su_is_deterministic(tmp_path: Path) -> None:
    a = nhan_su.build(tmp_path / "a.sqlite", seed=1)
    b = nhan_su.build(tmp_path / "b.sqlite", seed=1)
    c = nhan_su.build(tmp_path / "c.sqlite", seed=2)
    assert _dump(a) == _dump(b)
    assert _dump(a) != _dump(c)


def test_nhan_su_exactly_one_employee_has_no_manager(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    res = execute_sql(db, "SELECT ma_nhan_vien FROM nhan_vien WHERE ma_quan_ly IS NULL")
    assert res.ok and res.rows == [(1,)]


def test_nhan_su_people_join_after_they_are_adults(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    res = execute_sql(
        db,
        "SELECT COUNT(*) FROM nhan_vien "
        "WHERE CAST(strftime('%Y', ngay_vao_lam) AS INTEGER) "
        "- CAST(strftime('%Y', ngay_sinh) AS INTEGER) < 22",
    )
    assert res.ok and res.rows[0][0] == 0


def test_nhan_su_leave_ends_on_or_after_it_starts(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    res = execute_sql(db, "SELECT COUNT(*) FROM nghi_phep WHERE den_ngay < tu_ngay")
    assert res.ok and res.rows[0][0] == 0


def test_nhan_su_some_employees_never_took_leave(tmp_path: Path) -> None:
    db = nhan_su.build(tmp_path / "nhan_su.sqlite")
    res = execute_sql(
        db,
        "SELECT COUNT(*) FROM nhan_vien "
        "WHERE ma_nhan_vien NOT IN (SELECT ma_nhan_vien FROM nghi_phep)",
    )
    assert res.ok and res.rows[0][0] > 0


def test_build_all_uses_spider_layout(tmp_path: Path) -> None:
    from vitinsql.custom_dbs import build_all

    paths = build_all(tmp_path)
    assert set(paths) == {"ban_hang", "quan_an", "nhan_su", "truong_hoc", "thu_vien"}
    for name, p in paths.items():
        assert p == tmp_path / name / f"{name}.sqlite" and p.exists()


@pytest.mark.parametrize("module", [truong_hoc, thu_vien], ids=["truong_hoc", "thu_vien"])
def test_new_dbs_are_valid_full_and_deterministic(module, tmp_path: Path) -> None:
    db = module.build(tmp_path / "a.sqlite")
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()
    schema = load_schema(db)
    assert len(schema.tables) == 7
    for t in schema.tables:
        res = execute_sql(db, f'SELECT COUNT(*) FROM "{t.name}"')
        assert res.ok and res.rows[0][0] > 0, t.name
    assert _dump(db) == _dump(module.build(tmp_path / "b.sqlite"))


def test_truong_hoc_grades_are_null_only_in_current_term(tmp_path: Path) -> None:
    db = truong_hoc.build(tmp_path / "t.sqlite")
    rows = execute_sql(db, "SELECT l.hoc_ky, d.diem IS NULL, COUNT(*) FROM dang_ky d "
                           "JOIN lop_hoc_phan l ON d.ma_hoc_phan = l.ma_hoc_phan "
                           "GROUP BY 1, 2").rows
    assert {(hk, is_null) for hk, is_null, _ in rows} == {
        ("2024-1", 0), ("2024-2", 0), (truong_hoc.CURRENT_TERM, 1)}
    res = execute_sql(db, "SELECT MIN(diem), MAX(diem) FROM dang_ky")
    assert 0 <= res.rows[0][0] <= res.rows[0][1] <= 10
    never = execute_sql(db, "SELECT COUNT(*) FROM sinh_vien "
                            "WHERE ma_sinh_vien NOT IN (SELECT ma_sinh_vien FROM dang_ky)")
    assert never.rows[0][0] > 0


def test_thu_vien_loans_and_many_to_many(tmp_path: Path) -> None:
    db = thu_vien.build(tmp_path / "t.sqlite")
    co_authored = execute_sql(db, "SELECT COUNT(*) FROM (SELECT ma_sach FROM sach_tac_gia "
                                  "GROUP BY ma_sach HAVING COUNT(*) > 1)")
    assert co_authored.rows[0][0] >= 2
    bad = execute_sql(db, "SELECT COUNT(*) FROM phieu_muon WHERE han_tra <= ngay_muon "
                          "OR (ngay_tra IS NOT NULL AND ngay_tra < ngay_muon) "
                          "OR ngay_muon > '2025-12-31' OR ngay_tra > '2025-12-31'")
    assert bad.rows[0][0] == 0
    still_out = execute_sql(db, "SELECT COUNT(*) FROM phieu_muon WHERE ngay_tra IS NULL")
    assert still_out.rows[0][0] > 0
