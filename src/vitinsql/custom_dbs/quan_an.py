"""`quan_an`: a small restaurant chain (branches, menu, tables, bills).

Money is an integer number of VND. Dates are ISO text (`YYYY-MM-DD`). The last dishes on the menu
are never ordered on purpose, so questions like "which dishes never sold" have an answer.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date
from pathlib import Path

from vitinsql.custom_dbs import vn

DDL = """
CREATE TABLE chi_nhanh (
  ma_chi_nhanh INTEGER PRIMARY KEY,
  ten_chi_nhanh TEXT NOT NULL,
  quan TEXT NOT NULL,
  thanh_pho TEXT NOT NULL
);
CREATE TABLE mon_an (
  ma_mon INTEGER PRIMARY KEY,
  ten_mon TEXT NOT NULL,
  loai TEXT NOT NULL,
  gia INTEGER NOT NULL
);
CREATE TABLE ban (
  ma_ban INTEGER PRIMARY KEY,
  ma_chi_nhanh INTEGER NOT NULL REFERENCES chi_nhanh(ma_chi_nhanh),
  so_cho INTEGER NOT NULL
);
CREATE TABLE hoa_don (
  ma_hoa_don INTEGER PRIMARY KEY,
  ma_ban INTEGER NOT NULL REFERENCES ban(ma_ban),
  ngay TEXT NOT NULL,
  hinh_thuc_thanh_toan TEXT NOT NULL
);
CREATE TABLE chi_tiet_hoa_don (
  ma_hoa_don INTEGER NOT NULL REFERENCES hoa_don(ma_hoa_don),
  ma_mon INTEGER NOT NULL REFERENCES mon_an(ma_mon),
  so_luong INTEGER NOT NULL,
  PRIMARY KEY (ma_hoa_don, ma_mon)
);
"""

CHI_NHANH = [
    ("Chi nhánh Hoàn Kiếm", "Hoàn Kiếm", "Hà Nội"),
    ("Chi nhánh Cầu Giấy", "Cầu Giấy", "Hà Nội"),
    ("Chi nhánh Quận 1", "Quận 1", "Hồ Chí Minh"),
    ("Chi nhánh Hải Châu", "Hải Châu", "Đà Nẵng"),
]
MON_AN = [
    ("Gỏi cuốn", "Khai vị", 45_000), ("Chả giò", "Khai vị", 55_000),
    ("Súp cua", "Khai vị", 60_000), ("Nem nướng", "Khai vị", 70_000),
    ("Phở bò", "Món chính", 65_000), ("Bún chả", "Món chính", 60_000),
    ("Cơm tấm sườn", "Món chính", 55_000), ("Bún bò Huế", "Món chính", 62_000),
    ("Bánh xèo", "Món chính", 75_000), ("Mì Quảng", "Món chính", 58_000),
    ("Cá kho tộ", "Món chính", 120_000), ("Lẩu thái", "Món chính", 280_000),
    ("Trà đá", "Đồ uống", 5_000), ("Cà phê sữa", "Đồ uống", 29_000),
    ("Nước cam", "Đồ uống", 35_000), ("Sinh tố bơ", "Đồ uống", 40_000),
    ("Chè ba màu", "Tráng miệng", 30_000), ("Kem dừa", "Tráng miệng", 38_000),
    ("Bánh flan", "Tráng miệng", 25_000), ("Trái cây dĩa", "Tráng miệng", 65_000),
]
THANH_TOAN = ["Tiền mặt", "Tiền mặt", "Chuyển khoản", "Thẻ"]


def build(
    path: str | Path, seed: int = 20260102, ban_moi_chi_nhanh: int = 8, n_hoa_don: int = 250
) -> Path:
    """Create the database at `path` (replacing any file there). Same seed, same data."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)

    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)
        con.executemany(
            "INSERT INTO chi_nhanh VALUES (?, ?, ?, ?)",
            [(i, *row) for i, row in enumerate(CHI_NHANH, start=1)],
        )
        con.executemany(
            "INSERT INTO mon_an VALUES (?, ?, ?, ?)",
            [(i, *row) for i, row in enumerate(MON_AN, start=1)],
        )

        ma_ban = 0
        for ma_cn in range(1, len(CHI_NHANH) + 1):
            for _ in range(ban_moi_chi_nhanh):
                ma_ban += 1
                con.execute(
                    "INSERT INTO ban VALUES (?, ?, ?)", (ma_ban, ma_cn, rng.choice([2, 4, 4, 6, 8]))
                )

        # Bills only use the first 90% of the menu, so some dishes never sold.
        sold = list(range(1, int(len(MON_AN) * 0.9) + 1))
        for ma_hd in range(1, n_hoa_don + 1):
            con.execute(
                "INSERT INTO hoa_don VALUES (?, ?, ?, ?)",
                (ma_hd, rng.randint(1, ma_ban),
                 vn.random_date(rng, date(2025, 1, 1), date(2025, 9, 30)),
                 rng.choice(THANH_TOAN)),
            )
            for mon in rng.sample(sold, rng.randint(1, 5)):
                con.execute(
                    "INSERT INTO chi_tiet_hoa_don VALUES (?, ?, ?)", (ma_hd, mon, rng.randint(1, 4))
                )
        con.commit()
    finally:
        con.close()
    return path
