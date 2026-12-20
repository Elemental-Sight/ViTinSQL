"""Hand-made Vietnamese SQLite databases, only for out-of-domain evaluation (never training)."""

from __future__ import annotations

from pathlib import Path

from vitinsql.custom_dbs import ban_hang, nhan_su, quan_an, thu_vien, truong_hoc

BUILDERS = {
    "ban_hang": ban_hang.build,
    "quan_an": quan_an.build,
    "nhan_su": nhan_su.build,
    "truong_hoc": truong_hoc.build,
    "thu_vien": thu_vien.build,
}


def build_all(out_dir: str | Path) -> dict[str, Path]:
    """Build every custom database as `<out_dir>/<db_id>/<db_id>.sqlite` (Spider's layout)."""
    out = Path(out_dir)
    return {name: build(out / name / f"{name}.sqlite") for name, build in BUILDERS.items()}
