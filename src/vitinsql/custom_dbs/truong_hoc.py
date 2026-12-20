"""`truong_hoc`: a small university (faculties, lecturers, classes, students, courses, grades).

Students enrol in course sections (`lop_hoc_phan`) through `dang_ky`, a many-to-many table.
`dang_ky.diem` is a grade out of 10 with one decimal; it is NULL for the current term, which is
not graded yet. Some lecturers have no email (NULL) and some sections are online (`phong` NULL).
`ho_ten` exists in both `sinh_vien` and `giang_vien`, and `ma_khoa` in four tables, on purpose:
the model has to pick the right table. Dates are ISO text (`YYYY-MM-DD`).
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date
from pathlib import Path

from vitinsql.custom_dbs import vn

DDL = """
CREATE TABLE khoa (
  ma_khoa INTEGER PRIMARY KEY,
  ten_khoa TEXT NOT NULL
);
CREATE TABLE giang_vien (
  ma_giang_vien INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  hoc_vi TEXT NOT NULL,
  email TEXT,
  ma_khoa INTEGER NOT NULL REFERENCES khoa(ma_khoa)
);
CREATE TABLE lop (
  ma_lop INTEGER PRIMARY KEY,
  ten_lop TEXT NOT NULL,
  nam_nhap_hoc INTEGER NOT NULL,
  ma_khoa INTEGER NOT NULL REFERENCES khoa(ma_khoa)
);
CREATE TABLE sinh_vien (
  ma_sinh_vien INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  gioi_tinh TEXT NOT NULL,
  ngay_sinh TEXT NOT NULL,
  que_quan TEXT NOT NULL,
  ma_lop INTEGER NOT NULL REFERENCES lop(ma_lop)
);
CREATE TABLE mon_hoc (
  ma_mon INTEGER PRIMARY KEY,
  ten_mon TEXT NOT NULL,
  so_tin_chi INTEGER NOT NULL,
  ma_khoa INTEGER NOT NULL REFERENCES khoa(ma_khoa)
);
CREATE TABLE lop_hoc_phan (
  ma_hoc_phan INTEGER PRIMARY KEY,
  ma_mon INTEGER NOT NULL REFERENCES mon_hoc(ma_mon),
  ma_giang_vien INTEGER NOT NULL REFERENCES giang_vien(ma_giang_vien),
  hoc_ky TEXT NOT NULL,
  phong TEXT
);
CREATE TABLE dang_ky (
  ma_sinh_vien INTEGER NOT NULL REFERENCES sinh_vien(ma_sinh_vien),
  ma_hoc_phan INTEGER NOT NULL REFERENCES lop_hoc_phan(ma_hoc_phan),
  diem REAL,
  PRIMARY KEY (ma_sinh_vien, ma_hoc_phan)
);
"""

KHOA = ["Công nghệ thông tin", "Kinh tế", "Ngoại ngữ", "Cơ khí"]
# (course name, credits, faculty index from 1)
MON_HOC = [
    ("Lập trình Python", 3, 1), ("Cơ sở dữ liệu", 3, 1), ("Mạng máy tính", 3, 1),
    ("Trí tuệ nhân tạo", 4, 1), ("Kinh tế vi mô", 3, 2), ("Marketing căn bản", 2, 2),
    ("Nguyên lý kế toán", 3, 2), ("Tiếng Anh giao tiếp", 2, 3), ("Biên dịch", 3, 3),
    ("Vẽ kỹ thuật", 2, 4), ("Sức bền vật liệu", 3, 4), ("Toán cao cấp", 4, 1),
]
HOC_VI = ["Thạc sĩ", "Thạc sĩ", "Tiến sĩ", "Tiến sĩ", "Phó giáo sư"]
HOC_KY = ["2024-1", "2024-2", "2025-1"]  # 2025-1 is the current term: no grades yet
CURRENT_TERM = "2025-1"
_SLUG = {"Công nghệ thông tin": "CNTT", "Kinh tế": "KT", "Ngoại ngữ": "NN", "Cơ khí": "CK"}


def _room(rng: random.Random) -> str | None:
    """About one section in five is online (no room)."""
    if rng.random() < 0.2:
        return None
    return f"{rng.choice('ABC')}{rng.randint(1, 5)}0{rng.randint(1, 9)}"


def build(path: str | Path, seed: int = 20260104, n_sinh_vien: int = 80) -> Path:
    """Create the database at `path` (replacing any file there). Same seed, same data."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)

    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)
        con.executemany("INSERT INTO khoa VALUES (?, ?)",
                        [(i, t) for i, t in enumerate(KHOA, start=1)])

        # Three lecturers per faculty; every third has no email.
        gv_by_khoa: dict[int, list[int]] = {}
        ma_gv = 0
        for ma_khoa in range(1, len(KHOA) + 1):
            for _ in range(3):
                ma_gv += 1
                ten = vn.ho_ten(rng, vn.gioi_tinh(rng))
                email = None if ma_gv % 3 == 0 else f"gv{ma_gv:03d}@truong.edu.vn"
                con.execute("INSERT INTO giang_vien VALUES (?, ?, ?, ?, ?)",
                            (ma_gv, ten, rng.choice(HOC_VI), email, ma_khoa))
                gv_by_khoa.setdefault(ma_khoa, []).append(ma_gv)

        # Two classes per faculty, intakes 2022 and 2023.
        ma_lop = 0
        for ma_khoa, ten_khoa in enumerate(KHOA, start=1):
            for nam in (2022, 2023):
                ma_lop += 1
                con.execute("INSERT INTO lop VALUES (?, ?, ?, ?)",
                            (ma_lop, f"{_SLUG[ten_khoa]}-K{nam - 2000}", nam, ma_khoa))
        n_lop = ma_lop

        for ma_sv in range(1, n_sinh_vien + 1):
            gt = vn.gioi_tinh(rng)
            ma_l = rng.randint(1, n_lop)
            nam_sinh = 2004 if ma_l % 2 == 1 else 2005
            con.execute(
                "INSERT INTO sinh_vien VALUES (?, ?, ?, ?, ?, ?)",
                (ma_sv, vn.ho_ten(rng, gt), gt,
                 vn.random_date(rng, date(nam_sinh, 1, 1), date(nam_sinh, 12, 31)),
                 rng.choice(vn.THANH_PHO), ma_l),
            )

        con.executemany("INSERT INTO mon_hoc VALUES (?, ?, ?, ?)",
                        [(i, *row) for i, row in enumerate(MON_HOC, start=1)])

        # Sections: each course in two of the three terms; the last course is never opened.
        ma_hp = 0
        sections: list[tuple[int, str]] = []
        for ma_mon, (_, _, ma_khoa) in enumerate(MON_HOC[:-1], start=1):
            for hk in sorted(rng.sample(HOC_KY, 2)):
                ma_hp += 1
                con.execute("INSERT INTO lop_hoc_phan VALUES (?, ?, ?, ?, ?)",
                            (ma_hp, ma_mon, rng.choice(gv_by_khoa[ma_khoa]), hk, _room(rng)))
                sections.append((ma_hp, hk))

        # Each student takes 3 to 6 sections; the last 5 students have not enrolled yet.
        for ma_sv in range(1, n_sinh_vien - 4):
            for ma_hp, hk in rng.sample(sections, rng.randint(3, 6)):
                diem = None if hk == CURRENT_TERM else round(rng.uniform(3.0, 10.0), 1)
                con.execute("INSERT INTO dang_ky VALUES (?, ?, ?)", (ma_sv, ma_hp, diem))
        con.commit()
    finally:
        con.close()
    return path
