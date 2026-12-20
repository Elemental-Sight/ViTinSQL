"""Rephrase template questions of `test_ood` with an LLM, keeping the gold SQL untouched.

The model sees the template question and its gold SQL and returns one more natural Vietnamese
question. The SQL is never changed. A rephrasing is accepted only if it is one line, of sane length,
different from the template (and from the other variants of the same query), and still contains
every slot value exactly as written in the template question (a name, a number, a date); otherwise
the template question is kept. The owner then reviews a sample by reading the question next to the
query's result.

With `variants=k`, each query gets k questions written in different styles; their ids are
`<template candidate id>-v1`, `-v2`, ... and `source_id` points back to the candidate.

Progress is appended line by line, so a stopped run (budget, network) resumes where it ended.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vitinsql.llm.client import BudgetExceeded, DeepSeekClient

SYSTEM = (
    "Bạn là người viết câu hỏi tiếng Việt cho một bộ đề kiểm tra mô hình chuyển câu hỏi thành SQL. "
    "Bạn nhận một câu hỏi mẫu và câu SQL là đáp án của nó. Hãy viết lại câu hỏi cho tự nhiên, như "
    "một người dùng thật hỏi (có thể dùng văn nói), nhưng phải giữ đúng nghĩa của câu SQL: không "
    "thêm, bớt hay đổi điều kiện, không đổi thứ được hỏi (các cột cần trả về, thứ tự sắp xếp, số "
    "lượng). Đổi cách diễn đạt rõ rệt (từ ngữ, cấu trúc câu), không chỉ thêm vài từ vào câu mẫu. "
    "Không nhắc tới SQL, tên bảng hay tên cột. Chỉ trả về đúng một câu hỏi trên một dòng."
)

# Styles vary the wording; picked from the id and the variant number, so reruns are stable.
STYLES = [
    "văn nói thân mật, như nhắn tin",
    "ngắn gọn, tối đa khoảng 12 từ",
    "lịch sự, như nhân viên hỏi quản lý",
    "như một yêu cầu bắt đầu bằng \"Cho tôi\", \"Liệt kê\" hoặc \"Hãy\"",
    "đặt từ hỏi ở cuối câu nếu tự nhiên",
]


def style_for(item_id: str, variant: int = 1) -> str:
    return STYLES[(sum(item_id.encode("utf-8")) + variant - 1) % len(STYLES)]


def build_messages(item: dict[str, Any], variant: int = 1) -> list[dict[str, str]]:
    keep = list(item.get("slot_text", {}).values())
    lines = [
        f"Câu hỏi mẫu: {item['question_vi']}",
        f"SQL đáp án: {item['gold_sql']}",
        f"Giọng văn: {style_for(item['id'], variant)}",
    ]
    if keep:
        lines.append("Giữ nguyên, chép đúng từng ký tự các giá trị: " + "; ".join(keep))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def check_rephrase(
    text: str, item: dict[str, Any], others: set[str] | None = None
) -> tuple[str, str | None]:
    """Clean the model reply and return (question, rejection_reason or None)."""
    q = text.strip().strip("`\"'“”").strip()
    if "\n" in q:
        return q, "multi_line"
    if not 5 <= len(q) <= 300:
        return q, "length"
    if q.casefold() == item["question_vi"].casefold():
        return q, "unchanged"
    if others and q.casefold() in others:
        return q, "duplicate"
    for value in item.get("slot_text", {}).values():
        core = value.removeprefix("ngày ")  # "từ 01/01/2023" keeps the date without "ngày"
        if core.casefold() not in q.casefold():
            return q, f"lost_value:{value}"
    return q, None


def rephrase_file(
    inp: str | Path,
    out: str | Path,
    client: DeepSeekClient,
    limit: int | None = None,
    variants: int = 1,
    retry_rejected: bool = False,
) -> dict[str, Any]:
    """Rephrase up to `limit` new (item, variant) pairs of `inp` (JSONL); append them to `out`."""
    items = [json.loads(x) for x in Path(inp).read_text(encoding="utf-8").splitlines() if x]
    jobs = [(it, k) for it in items for k in range(1, variants + 1)]
    out_path = Path(out)
    done: set[str] = set()
    accepted_by_source: dict[str, set[str]] = {}
    if out_path.exists():
        lines = [x for x in out_path.read_text(encoding="utf-8").splitlines() if x]
        if retry_rejected:  # drop rejected rows so they are asked again
            lines = [x for x in lines if json.loads(x).get("rephrase_status") == "accepted"]
            out_path.write_text("".join(x + "\n" for x in lines), encoding="utf-8", newline="\n")
        for line in lines:
            if line:
                row = json.loads(line)
                done.add(row["id"])
                if row.get("rephrase_status") == "accepted":
                    accepted_by_source.setdefault(row["source_id"], set()).add(
                        row["question_vi"].casefold()
                    )
    todo = [(it, k) for it, k in jobs if f"{it['id']}-v{k}" not in done]
    if limit is not None:
        todo = todo[:limit]
    stats: dict[str, Any] = {"processed": 0, "accepted": 0, "rejected": {}, "stopped": None}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8", newline="\n") as f:
        for item, k in todo:
            try:
                reply = client.chat(build_messages(item, k), max_tokens=200, temperature=0.8,
                                    purpose=f"ood_rephrase:{item['id']}-v{k}")
            except BudgetExceeded as exc:
                stats["stopped"] = str(exc)
                break
            others = accepted_by_source.setdefault(item["id"], set())
            question, reason = check_rephrase(reply, item, others)
            row = dict(item)
            row["id"] = f"{item['id']}-v{k}"
            row["source_id"] = item["id"]
            row["question_template"] = item["question_vi"]
            row["style"] = style_for(item["id"], k)
            row["rephrase_model"] = client.model
            if reason is None:
                row["question_vi"] = question
                row["translation_method"] = f"{client.model}-rephrase"
                row["rephrase_status"] = "accepted"
                others.add(question.casefold())
                stats["accepted"] += 1
            else:
                row["rejected_rephrase"] = question
                row["rephrase_status"] = f"rejected:{reason}"
                key = reason.split(":")[0]
                stats["rejected"][key] = stats["rejected"].get(key, 0) + 1
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            stats["processed"] += 1
    stats["remaining"] = len(jobs) - len(done & {f"{i['id']}-v{k}" for i, k in jobs})
    stats["remaining"] -= stats["processed"]
    stats["run_cost_usd"] = client.run_cost
    stats["total_spent_usd"] = client.ledger.spent(client.cfg.provider)
    return stats
