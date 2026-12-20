"""Owner review of `test_ood` and the final build of the eval file.

The decisions live in `configs/test_ood_review.yaml` (committed, so the set is reproducible):
- `use_template`: ids whose rephrasing drifted from the gold SQL; the template question, which
  is correct by construction, is used instead;
- `drop`: ids removed entirely (a candidate id like `ood-x-001` removes all its variants);
- `notes`: comments shown next to an item in the review file;
- `reviewed_by_owner`: the final build refuses to run until the owner sets it to true, because
  AGENTS.md requires the owner to review the `test_ood` questions.

The final rows use the same fields as `dev_in_domain.jsonl`, including the prompt `messages`, so
the existing evaluation code runs on them unchanged.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict

from vitinsql.db import load_schema, serialize_schema
from vitinsql.prompts import build_messages


class ReviewDecisions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewed_by_owner: bool = False
    use_template: list[str] = []
    drop: list[str] = []
    notes: dict[str, str] = {}


def load_decisions(path: str | Path) -> ReviewDecisions:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return ReviewDecisions(**raw)


def _read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if isinstance(v, int) and abs(v) >= 10000:
        return f"{v:,}".replace(",", ".")
    return str(v)


def _result_line(c: dict[str, Any]) -> str:
    shown = "; ".join(" | ".join(_fmt(v) for v in row) for row in c["preview"])
    more = f" … (tổng {c['n_rows']} dòng)" if c["n_rows"] > len(c["preview"]) else ""
    return shown + more


def write_review(
    checked: str | Path,
    sql_file: str | Path,
    decisions: ReviewDecisions,
    out: str | Path,
    sample_per_db: int = 8,
    seed: int = 0,
) -> dict[str, int]:
    """Write a Markdown review sheet: flagged items first, then a random sample per database."""
    rows = _read_jsonl(checked)
    cands = {c["id"]: c for c in _read_jsonl(sql_file)}

    def block(r: dict[str, Any]) -> list[str]:
        rid = r["id"].removeprefix("ood-")
        lines = [f"**{rid}**. {r['question_vi']}"]
        if r["id"] in decisions.notes:
            lines.append(f"  - 🔎 {decisions.notes[r['id']]}")
        if r["id"] in decisions.use_template:
            lines.append("  - ➡️ Đề xuất: dùng câu mẫu gốc thay cho câu viết lại.")
        lines.append(f"  - Câu mẫu gốc: {r['question_template']}")
        lines.append(f"  - Kết quả đúng: {_result_line(cands[r['source_id']])}")
        return [*lines, ""]

    flagged = [r for r in rows if r.get("roundtrip_flag") == "review"]
    rest = [r for r in rows
            if r.get("roundtrip_flag") != "review" and r.get("rephrase_status") == "accepted"]
    rng = random.Random(seed)
    sample: list[dict[str, Any]] = []
    for db_id in sorted({r["db_id"] for r in rest}):
        pool = [r for r in rest if r["db_id"] == db_id]
        sample += rng.sample(pool, min(sample_per_db, len(pool)))
    sample.sort(key=lambda r: r["id"])

    out_lines = [
        "# Duyệt câu hỏi test_ood", "",
        "Đọc **câu hỏi**, nhìn **kết quả đúng** (do SQL viết tay trả về). Câu nào kết quả không "
        "trả lời đúng câu hỏi, hoặc câu hỏi mập mờ, ghi lại mã câu. Không cần đọc SQL.", "",
        f"## Phần 1: {len(flagged)} câu bị gắn cờ (model mạnh không làm lại được đáp án)", "",
        "Có nhận xét và đề xuất của Claude; bạn chỉ cần đồng ý hoặc sửa.", "",
    ]
    for r in flagged:
        out_lines += block(r)
    out_lines += [f"## Phần 2: {len(sample)} câu ngẫu nhiên ({sample_per_db} mỗi database) "
                  "trong số câu đã qua kiểm tra", "",
                  "Để xem bộ lọc có bỏ sót câu sai không.", ""]
    for r in sample:
        out_lines += block(r)
    Path(out).write_text("\n".join(out_lines), encoding="utf-8", newline="\n")
    return {"flagged": len(flagged), "sampled": len(sample)}


def build_test_ood(
    checked: str | Path,
    sql_file: str | Path,
    decisions: ReviewDecisions,
    db_root: str | Path,
    out: str | Path,
    sample_rows: int = 3,
) -> dict[str, Any]:
    """Write the final `test_ood.jsonl` (eval format) after the owner's review."""
    if not decisions.reviewed_by_owner:
        raise PermissionError("test_ood is not reviewed yet: the owner must set "
                              "reviewed_by_owner: true in configs/test_ood_review.yaml")
    rows = _read_jsonl(checked)
    cands = {c["id"]: c for c in _read_jsonl(sql_file)}
    known = {r["id"] for r in rows} | set(cands)
    unknown = [i for i in [*decisions.use_template, *decisions.drop] if i not in known]
    if unknown:
        raise ValueError(f"unknown ids in the review decisions: {unknown}")
    drop = set(decisions.drop)
    schemas: dict[str, str] = {}
    out_rows: list[dict[str, Any]] = []
    for r in rows:
        if r["id"] in drop or r["source_id"] in drop:
            continue
        cand = cands[r["source_id"]]  # gold SQL always comes from the template candidates
        use_template = r["id"] in decisions.use_template or r["rephrase_status"] != "accepted"
        question = cand["question_vi"] if use_template else r["question_vi"]
        if r["db_id"] not in schemas:
            db = Path(db_root) / r["db_id"] / f"{r['db_id']}.sqlite"
            schemas[r["db_id"]] = serialize_schema(load_schema(db), sample_rows)
        out_rows.append({
            "id": r["id"],
            "db_id": r["db_id"],
            "question_vi": question,
            "gold_sql": cand["gold_sql"],
            "sql_class": cand["sql_class"],
            "translation_method": "template" if use_template else r["translation_method"],
            "source_id": r["source_id"],
            "template_id": cand["template_id"],
            "roundtrip_flag": r.get("roundtrip_flag"),
            "messages": build_messages(schemas[r["db_id"]], question),
        })
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out_rows),
                    encoding="utf-8", newline="\n")
    by_db: dict[str, int] = {}
    by_method: dict[str, int] = {}
    for x in out_rows:
        by_db[x["db_id"]] = by_db.get(x["db_id"], 0) + 1
        by_method[x["translation_method"]] = by_method.get(x["translation_method"], 0) + 1
    return {"total": len(out_rows), "queries": len({x["source_id"] for x in out_rows}),
            "by_db": by_db, "by_translation_method": by_method}
