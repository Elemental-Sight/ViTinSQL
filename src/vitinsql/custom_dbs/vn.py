"""Small Vietnamese data helpers shared by the custom databases.

Names and places come from fixed lists and are picked with a seeded `random.Random`, so a given
seed always gives the same data (no dependency on a Faker version).
"""

from __future__ import annotations

import random
from datetime import date, timedelta

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ"]
DEM_NAM = ["Văn", "Hữu", "Đức", "Minh", "Quốc", "Thành", "Anh"]
DEM_NU = ["Thị", "Ngọc", "Thu", "Kim", "Mai", "Bích", "Phương"]
TEN_NAM = ["Hùng", "Dũng", "Nam", "Long", "Tuấn", "Khoa", "Phúc", "Sơn", "Bình", "Hiếu", "Trung"]
TEN_NU = ["Lan", "Hoa", "Linh", "Trang", "Hương", "Thảo", "Ngân", "Vy", "Yến", "Nhung", "Mai"]
THANH_PHO = ["Hà Nội", "Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Huế", "Nha Trang"]


def ho_ten(rng: random.Random, gioi_tinh: str) -> str:
    """A full name for `gioi_tinh` in {"Nam", "Nữ"}."""
    dem, ten = (DEM_NAM, TEN_NAM) if gioi_tinh == "Nam" else (DEM_NU, TEN_NU)
    return f"{rng.choice(HO)} {rng.choice(dem)} {rng.choice(ten)}"


def gioi_tinh(rng: random.Random) -> str:
    return rng.choice(["Nam", "Nữ"])


def random_date(rng: random.Random, start: date, end: date) -> str:
    """ISO date (`YYYY-MM-DD`) between `start` and `end`, both included."""
    return (start + timedelta(days=rng.randint(0, (end - start).days))).isoformat()
