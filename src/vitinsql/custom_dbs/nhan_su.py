"""`nhan_su`: a small company's staff (departments, positions, employees, leave).

Salary is an integer number of VND per month. Dates are ISO text (`YYYY-MM-DD`).
`nhan_vien.ma_quan_ly` points back at `nhan_vien`: the director has NULL, department heads report
to the director, everyone else reports to their department head. Some employees never took leave.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date
from pathlib import Path

from vitinsql.custom_dbs import vn

DDL = """
CREATE TABLE phong_ban (
  ma_phong_ban INTEGER PRIMARY KEY,
  ten_phong_ban TEXT NOT NULL,
  thanh_pho TEXT NOT NULL
);
CREATE TABLE chuc_vu (
  ma_chuc_vu INTEGER PRIMARY KEY,
  ten_chuc_vu TEXT NOT NULL,
  luong_co_ban INTEGER NOT NULL
);
CREATE TABLE nhan_vien (
  ma_nhan_vien INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  gioi_tinh TEXT NOT NULL,
  ngay_sinh TEXT NOT NULL,
  ngay_vao_lam TEXT NOT NULL,
  ma_phong_ban INTEGER NOT NULL REFERENCES phong_ban(ma_phong_ban),
  ma_chuc_vu INTEGER NOT NULL REFERENCES chuc_vu(ma_chuc_vu),
  luong INTEGER NOT NULL,
  ma_quan_ly INTEGER REFERENCES nhan_vien(ma_nhan_vien)
);
CREATE TABLE nghi_phep (
  ma_nghi_phep INTEGER PRIMARY KEY,
  ma_nhan_vien INTEGER NOT NULL REFERENCES nhan_vien(ma_nhan_vien),
  tu_ngay TEXT NOT NULL,
  den_ngay TEXT NOT NULL,
  ly_do TEXT NOT NULL
);
"""

PHONG_BAN = [
    ("Ban giám đốc", "Hà Nội"), ("Kỹ thuật", "Hà Nội"), ("Kinh doanh", "Hồ Chí Minh"),
    ("Nhân sự", "Hà Nội"), ("Kế toán", "Đà Nẵng"),
]
# (name, base salary). Index 0 is the director, 1 the department head; the rest are staff levels.
CHUC_VU = [
    ("Giám đốc", 45_000_000), ("Trưởng phòng", 28_000_000), ("Chuyên viên", 16_000_000),
    ("Nhân viên", 11_000_000), ("Thực tập sinh", 4_500_000),
]
LY_DO = ["Nghỉ ốm", "Việc gia đình", "Du lịch", "Khám sức khỏe", "Nghỉ phép năm"]


def build(path: str | Path, seed: int = 20260103, n_nhan_vien: int = 50, n_nghi: int = 40) -> Path:
    """Create the database at `path` (replacing any file there). Same seed, same data."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    n_pb = len(PHONG_BAN)
    assert n_nhan_vien > n_pb, "need at least one employee besides the department heads"

    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)
        con.executemany(
            "INSERT INTO phong_ban VALUES (?, ?, ?)",
            [(i, *row) for i, row in enumerate(PHONG_BAN, start=1)],
        )
        con.executemany(
            "INSERT INTO chuc_vu VALUES (?, ?, ?)",
            [(i, *row) for i, row in enumerate(CHUC_VU, start=1)],
        )

        # Employees 1..n_pb are the heads of departments 1..n_pb; employee 1 is the director.
        for ma in range(1, n_nhan_vien + 1):
            gt = vn.gioi_tinh(rng)
            nam_sinh = rng.randint(1975, 2002)
            ngay_sinh = vn.random_date(rng, date(nam_sinh, 1, 1), date(nam_sinh, 12, 31))
            som_nhat = max(2015, nam_sinh + 22)
            ngay_vao = vn.random_date(rng, date(som_nhat, 1, 1), date(2025, 6, 30))
            if ma <= n_pb:
                ma_pb, ma_cv = ma, 1 if ma == 1 else 2
                ma_ql = None if ma == 1 else 1
            else:
                ma_pb = rng.randint(1, n_pb)
                ma_cv = rng.choice([3, 3, 4, 4, 4, 5])
                ma_ql = ma_pb  # the head of department k is employee k
            luong = round(CHUC_VU[ma_cv - 1][1] * rng.uniform(0.9, 1.3), -5)
            con.execute(
                "INSERT INTO nhan_vien VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ma, vn.ho_ten(rng, gt), gt, ngay_sinh, ngay_vao, ma_pb, ma_cv, int(luong), ma_ql),
            )

        # Leave is only taken by the first 80% of employees, so some never took any.
        co_nghi = max(1, int(n_nhan_vien * 0.8))
        for ma_nghi in range(1, n_nghi + 1):
            tu = date.fromisoformat(vn.random_date(rng, date(2025, 1, 1), date(2025, 11, 30)))
            den = date.fromordinal(tu.toordinal() + rng.randint(0, 4))
            con.execute(
                "INSERT INTO nghi_phep VALUES (?, ?, ?, ?, ?)",
                (ma_nghi, rng.randint(1, co_nghi), tu.isoformat(), den.isoformat(),
                 rng.choice(LY_DO)),
            )
        con.commit()
    finally:
        con.close()
    return path
