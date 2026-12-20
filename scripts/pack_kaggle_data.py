"""Pack the processed data into one zip you can upload as a private Kaggle dataset.

Contents (small on purpose, the full Spider is 1.8 GB and not needed):
  train.jsonl, dev_in_domain.jsonl      prompts + answers (schema is already inside the prompts)
  train_distill.jsonl                   SFT v2 answers (`vitinsql data build-distill`), if built
  database/<db_id>/<db_id>.sqlite       only the DBs that dev samples run against (for grading)

Run:  uv run python scripts/pack_kaggle_data.py
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path


def dev_db_ids(dev_file: Path) -> list[str]:
    ids: set[str] = set()
    with dev_file.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                ids.add(json.loads(line)["db_id"])
    return sorted(ids)


def pack(processed: Path, db_root: Path, out: Path) -> dict[str, int]:
    train, dev = processed / "train.jsonl", processed / "dev_in_domain.jsonl"
    for p in (train, dev):
        if not p.exists():
            raise SystemExit(f"Missing {p}. Run `vitinsql data build` first.")
    db_ids = dev_db_ids(dev)
    missing = [d for d in db_ids if not (db_root / d / f"{d}.sqlite").exists()]
    if missing:
        raise SystemExit(f"Missing SQLite files for: {missing}")

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(train, "train.jsonl")
        z.write(dev, "dev_in_domain.jsonl")
        distilled = processed / "train_distill.jsonl"   # SFT v2, if built
        if distilled.exists():
            z.write(distilled, "train_distill.jsonl")
        for d in db_ids:
            z.write(db_root / d / f"{d}.sqlite", f"database/{d}/{d}.sqlite")
    return {"dbs": len(db_ids), "bytes": out.stat().st_size}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--processed", type=Path, default=Path("data/processed"))
    ap.add_argument("--db-root", type=Path, default=Path("data/spider/spider_data/database"))
    ap.add_argument("--out", type=Path, default=Path("dist/vitinsql-data.zip"))
    args = ap.parse_args()
    info = pack(args.processed, args.db_root, args.out)
    print(f"Wrote {args.out}: {info['dbs']} databases, {info['bytes'] / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
