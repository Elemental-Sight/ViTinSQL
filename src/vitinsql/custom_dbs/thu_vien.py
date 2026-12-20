"""`thu_vien`: a small public library (genres, authors, books, readers, librarians, loans).

Books and authors are linked through `sach_tac_gia` (many-to-many; a few books have two authors).
`phieu_muon.ngay_tra` is NULL while a book is still out; a loan is late when it was returned after
`han_tra`, or is still out past it. `ho_ten` exists in `tac_gia`, `ban_doc` and `thu_thu`, on
purpose. Titles and authors of real books are used as plain bibliographic facts (edition years, page
counts and copies are made up); readers, librarians and the two textbook authors are random names.
Dates are ISO text (`YYYY-MM-DD`); "today" is fixed at 2025-12-31.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from vitinsql.custom_dbs import vn

DDL = """
CREATE TABLE the_loai (
  ma_the_loai INTEGER PRIMARY KEY,
  ten_the_loai TEXT NOT NULL
);
CREATE TABLE tac_gia (
  ma_tac_gia INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  quoc_tich TEXT NOT NULL
);
CREATE TABLE sach (
  ma_sach INTEGER PRIMARY KEY,
  ten_sach TEXT NOT NULL,
  ma_the_loai INTEGER NOT NULL REFERENCES the_loai(ma_the_loai),
  nam_xuat_ban INTEGER NOT NULL,
  so_trang INTEGER NOT NULL,
  so_ban INTEGER NOT NULL
);
CREATE TABLE sach_tac_gia (
  ma_sach INTEGER NOT NULL REFERENCES sach(ma_sach),
  ma_tac_gia INTEGER NOT NULL REFERENCES tac_gia(ma_tac_gia),
  PRIMARY KEY (ma_sach, ma_tac_gia)
);
CREATE TABLE ban_doc (
  ma_ban_doc INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  loai_the TEXT NOT NULL,
  ngay_cap_the TEXT NOT NULL
);
CREATE TABLE thu_thu (
  ma_thu_thu INTEGER PRIMARY KEY,
  ho_ten TEXT NOT NULL,
  ca_lam TEXT NOT NULL
);
CREATE TABLE phieu_muon (
  ma_phieu INTEGER PRIMARY KEY,
  ma_ban_doc INTEGER NOT NULL REFERENCES ban_doc(ma_ban_doc),
  ma_sach INTEGER NOT NULL REFERENCES sach(ma_sach),
  ma_thu_thu INTEGER NOT NULL REFERENCES thu_thu(ma_thu_thu),
  ngay_muon TEXT NOT NULL,
  han_tra TEXT NOT NULL,
  ngay_tra TEXT
);
"""

THE_LOAI = ["Văn học Việt Nam", "Văn học nước ngoài", "Thiếu nhi", "Khoa học", "Kỹ năng sống",
            "Giáo trình"]
# Real authors (name, nationality); the two "Giáo trình" authors are added as random names.
TAC_GIA = [
    ("Nguyễn Nhật Ánh", "Việt Nam"), ("Tô Hoài", "Việt Nam"), ("Nam Cao", "Việt Nam"),
    ("Vũ Trọng Phụng", "Việt Nam"), ("Ngô Tất Tố", "Việt Nam"), ("Kim Lân", "Việt Nam"),
    ("Paulo Coelho", "Brazil"), ("Haruki Murakami", "Nhật Bản"),
    ("Antoine de Saint-Exupéry", "Pháp"),
    ("Dale Carnegie", "Mỹ"), ("Stephen Hawking", "Anh"), ("Yuval Noah Harari", "Israel"),
]
# (title, genre index from 1, publication year of the edition held, pages, author indexes from 1)
SACH = [
    ("Mắt biếc", 1, 2019, 300, [1]), ("Tôi thấy hoa vàng trên cỏ xanh", 1, 2018, 378, [1]),
    ("Cho tôi xin một vé đi tuổi thơ", 1, 2018, 216, [1]),
    ("Dế Mèn phiêu lưu ký", 3, 2020, 144, [2]),
    ("Chí Phèo", 1, 2017, 120, [3]), ("Số đỏ", 1, 2016, 248, [4]), ("Tắt đèn", 1, 2015, 196, [5]),
    ("Vợ nhặt", 1, 2019, 96, [6]), ("Nhà giả kim", 2, 2020, 228, [7]),
    ("Rừng Na Uy", 2, 2021, 552, [8]), ("Hoàng tử bé", 3, 2019, 104, [9]),
    ("Đắc nhân tâm", 5, 2021, 320, [10]), ("Lược sử thời gian", 4, 2022, 272, [11]),
    ("Sapiens: Lược sử loài người", 4, 2022, 560, [12]),
    ("Giáo trình Cơ sở dữ liệu", 6, 2023, 410, [13, 14]),
    ("Giáo trình Lập trình Python", 6, 2024, 380, [13]),
    ("Giáo trình Cấu trúc dữ liệu", 6, 2022, 350, [14, 13]),
    ("Kafka bên bờ biển", 2, 2020, 616, [8]),
]
LOAI_THE = ["Sinh viên", "Giáo viên", "Phổ thông"]
CA_LAM = ["Sáng", "Chiều", "Tối"]
TODAY = date(2025, 12, 31)


def build(path: str | Path, seed: int = 20260105, n_ban_doc: int = 50, n_phieu: int = 220) -> Path:
    """Create the database at `path` (replacing any file there). Same seed, same data."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)

    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)
        con.executemany("INSERT INTO the_loai VALUES (?, ?)",
                        [(i, t) for i, t in enumerate(THE_LOAI, start=1)])
        tac_gia = TAC_GIA + [(vn.ho_ten(rng, vn.gioi_tinh(rng)), "Việt Nam") for _ in range(2)]
        con.executemany("INSERT INTO tac_gia VALUES (?, ?, ?)",
                        [(i, *row) for i, row in enumerate(tac_gia, start=1)])
        for ma_sach, (ten, ma_tl, nam, trang, tgs) in enumerate(SACH, start=1):
            con.execute("INSERT INTO sach VALUES (?, ?, ?, ?, ?, ?)",
                        (ma_sach, ten, ma_tl, nam, trang, rng.randint(1, 6)))
            con.executemany("INSERT INTO sach_tac_gia VALUES (?, ?)",
                            [(ma_sach, tg) for tg in tgs])

        for ma in range(1, n_ban_doc + 1):
            con.execute("INSERT INTO ban_doc VALUES (?, ?, ?, ?)",
                        (ma, vn.ho_ten(rng, vn.gioi_tinh(rng)), rng.choice(LOAI_THE),
                         vn.random_date(rng, date(2020, 1, 1), date(2025, 6, 30))))
        for ma in range(1, 5):
            con.execute("INSERT INTO thu_thu VALUES (?, ?, ?)",
                        (ma, vn.ho_ten(rng, vn.gioi_tinh(rng)), CA_LAM[(ma - 1) % 3]))

        # Loans in 2025; the last 6 readers never borrowed and the last 2 books were never lent.
        for ma_phieu in range(1, n_phieu + 1):
            muon = date.fromisoformat(vn.random_date(rng, date(2025, 1, 2), date(2025, 12, 20)))
            han = muon + timedelta(days=14)
            r = rng.random()
            if muon > TODAY - timedelta(days=30) and r < 0.6:
                tra = None  # recent and still out
            elif r < 0.05:
                tra = None  # old and still out: overdue
            else:
                tra = min(muon + timedelta(days=rng.randint(1, 24)), TODAY)
            con.execute(
                "INSERT INTO phieu_muon VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ma_phieu, rng.randint(1, n_ban_doc - 6), rng.randint(1, len(SACH) - 2),
                 rng.randint(1, 4), muon.isoformat(), han.isoformat(),
                 tra.isoformat() if tra else None),
            )
        con.commit()
    finally:
        con.close()
    return path
