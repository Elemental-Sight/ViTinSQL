"""`ban_hang`: a small online shop (customers, products, orders).

Money is an integer number of VND. Dates are ISO text (`YYYY-MM-DD`). Some customers and products
have no orders on purpose, so questions like "which customers never ordered" have an answer.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date
from pathlib import Path

from vitinsql.custom_dbs import vn

DDL = """
CREATE TABLE khach_hang (
  ma_khach_hang INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  gioi_tinh TEXT NOT NULL,
  thanh_pho TEXT NOT NULL,
  ngay_dang_ky TEXT NOT NULL
);
CREATE TABLE danh_muc (
  ma_danh_muc INTEGER PRIMARY KEY,
  ten_danh_muc TEXT NOT NULL
);
CREATE TABLE san_pham (
  ma_san_pham INTEGER PRIMARY KEY,
  ten_san_pham TEXT NOT NULL,
  ma_danh_muc INTEGER NOT NULL REFERENCES danh_muc(ma_danh_muc),
  gia INTEGER NOT NULL,
  ton_kho INTEGER NOT NULL
);
CREATE TABLE don_hang (
  ma_don_hang INTEGER PRIMARY KEY,
  ma_khach_hang INTEGER NOT NULL REFERENCES khach_hang(ma_khach_hang),
  ngay_dat TEXT NOT NULL,
  trang_thai TEXT NOT NULL
);
CREATE TABLE chi_tiet_don_hang (
  ma_don_hang INTEGER NOT NULL REFERENCES don_hang(ma_don_hang),
  ma_san_pham INTEGER NOT NULL REFERENCES san_pham(ma_san_pham),
  so_luong INTEGER NOT NULL,
  don_gia INTEGER NOT NULL,
  PRIMARY KEY (ma_don_hang, ma_san_pham)
);
"""

# category -> [(product name, base price in VND)]
SAN_PHAM: dict[str, list[tuple[str, int]]] = {
    "Điện thoại": [("Điện thoại Galaxy A15", 4_990_000), ("Điện thoại Redmi 13", 3_790_000),
                   ("Điện thoại Oppo Reno 11", 8_490_000), ("Điện thoại iPhone 13", 12_990_000)],
    "Laptop": [("Laptop Acer Aspire 5", 13_490_000), ("Laptop Dell Inspiron 15", 15_990_000),
               ("Laptop Asus Vivobook", 12_490_000), ("Laptop HP Pavilion", 16_490_000)],
    "Phụ kiện": [("Tai nghe Bluetooth", 450_000), ("Sạc nhanh 20W", 220_000),
                 ("Ốp lưng silicon", 90_000), ("Chuột không dây", 180_000),
                 ("Bàn phím cơ", 790_000), ("Cáp USB-C", 70_000)],
    "Gia dụng": [("Nồi cơm điện", 1_290_000), ("Ấm siêu tốc", 350_000),
                 ("Máy xay sinh tố", 890_000), ("Quạt đứng", 750_000),
                 ("Bàn ủi hơi nước", 520_000)],
    "Sách": [("Sách Lập trình Python", 165_000), ("Sách Cơ sở dữ liệu", 189_000),
             ("Sách Học máy cơ bản", 245_000), ("Sách Tiếng Anh giao tiếp", 99_000)],
}
TRANG_THAI = ["Đã giao", "Đã giao", "Đã giao", "Đang giao", "Chờ xác nhận", "Đã hủy"]


def build(path: str | Path, seed: int = 20260101, n_khach: int = 60, n_don: int = 180) -> Path:
    """Create the database at `path` (replacing any file there). Same seed, same data."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)

    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)

        for i in range(1, n_khach + 1):
            gt = vn.gioi_tinh(rng)
            con.execute(
                "INSERT INTO khach_hang VALUES (?, ?, ?, ?, ?)",
                (i, vn.ho_ten(rng, gt), gt, rng.choice(vn.THANH_PHO),
                 vn.random_date(rng, date(2022, 1, 1), date(2024, 6, 30))),
            )

        gia: dict[int, int] = {}
        ma_sp = 0
        for ma_dm, (ten_dm, items) in enumerate(SAN_PHAM.items(), start=1):
            con.execute("INSERT INTO danh_muc VALUES (?, ?)", (ma_dm, ten_dm))
            for ten, base in items:
                ma_sp += 1
                gia[ma_sp] = base
                con.execute(
                    "INSERT INTO san_pham VALUES (?, ?, ?, ?, ?)",
                    (ma_sp, ten, ma_dm, base, rng.randint(0, 120)),
                )

        # Orders use only the first 85% of customers, so some customers never ordered.
        buyers = max(1, int(n_khach * 0.85))
        for ma_don in range(1, n_don + 1):
            con.execute(
                "INSERT INTO don_hang VALUES (?, ?, ?, ?)",
                (ma_don, rng.randint(1, buyers),
                 vn.random_date(rng, date(2024, 1, 1), date(2025, 6, 30)),
                 rng.choice(TRANG_THAI)),
            )
            for sp in rng.sample(sorted(gia), rng.randint(1, 4)):
                # The price at order time can differ a little from today's list price.
                don_gia = round(gia[sp] * rng.choice([0.95, 1.0, 1.0, 1.05]), -3)
                con.execute(
                    "INSERT INTO chi_tiet_don_hang VALUES (?, ?, ?, ?)",
                    (ma_don, sp, rng.randint(1, 5), int(don_gia)),
                )
        con.commit()
    finally:
        con.close()
    return path
