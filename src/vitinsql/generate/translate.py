"""Translate Spider train questions to Vietnamese with DeepSeek.

ViSpider marks 2,165 train samples as translated by GPT; those translations are not used (license
decision, `docs/licenses.md`). The English questions and SQL under them are Spider's own, written
by people, so translating them again recovers the samples. The GPT translation is never read here:
`load_english` keeps only the English question.

Steps: drop samples whose SQL fails or returns nothing, translate, check that text values survived,
then build rows with exactly the format of `train.jsonl`. Whether the meaning survived is checked
next with `vitinsql data distill --in <out>`: the teacher answers from the Vietnamese question
alone, and its result is compared with the gold result.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from vitinsql.data.build import build_rows
from vitinsql.data.clean import clean_samples
from vitinsql.data.config import DataConfig
from vitinsql.eval.dataset import Sample
from vitinsql.llm.client import BudgetExceeded, DeepSeekClient

SYSTEM = (
    "Bạn dịch câu hỏi về cơ sở dữ liệu từ tiếng Anh sang tiếng Việt. Bạn nhận câu hỏi tiếng Anh "
    "và câu SQL là đáp án của nó; dùng SQL để hiểu đúng ý câu hỏi. Dịch tự nhiên như người Việt "
    "hỏi, giữ đủ mọi điều kiện, thứ được hỏi, thứ tự được nhắc tới và số lượng; không thêm điều "
    "gì chỉ có trong SQL mà câu hỏi không nói. Các giá trị nằm trong dấu nháy của SQL (tên riêng, "
    "mã, nhãn) phải giữ nguyên tiếng Anh, chép đúng từng ký tự. Tránh câu dễ hiểu hai nghĩa: "
    "'distinct/different' là 'không trùng lặp'; 'number' chỉ mã hiệu là 'số hiệu', chỉ số lượng "
    "là 'bao nhiêu'; 'first name' là 'tên (không gồm họ)'. Không nhắc tới SQL, không dùng "
    "tên bảng hay tên cột có dấu gạch dưới. Chỉ trả về đúng một câu hỏi trên một dòng."
)

_QUOTED = re.compile(r"'([^']*)'|\"([^\"]*)\"")


def load_english(path: str | Path, method: str = "gpt") -> list[Sample]:
    """Samples of a ViSpider file with this `translation_method`, with the ENGLISH question."""
    return [
        Sample(id=str(x["id"]), db_id=x["db_id"], question=x["question"], gold_sql=x["query"],
               sql_class=x.get("sql_class"), translation_method=x["translation_method"])
        for x in json.loads(Path(path).read_text(encoding="utf-8"))
        if x["translation_method"] == method
    ]


def values_to_keep(question: str, sql: str) -> list[str]:
    """Text values of the SQL that the English question also spells out."""
    found = [(a or b).strip("% ") for a, b in _QUOTED.findall(sql)]
    return sorted({v for v in found if v and has_word(question, v)})


def has_word(text: str, value: str) -> bool:
    """`value` appears in `text` as whole words, ignoring case ('F' is not in 'left')."""
    return bool(re.search(rf"(?<!\w){re.escape(value)}(?!\w)", text, re.IGNORECASE))


def messages_for(sample: Sample) -> list[dict[str, str]]:
    lines = [f"Câu hỏi: {sample.question}", f"SQL: {sample.gold_sql}"]
    keep = values_to_keep(sample.question, sample.gold_sql)
    if keep:
        lines.append("Giữ nguyên các giá trị: " + "; ".join(keep))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def check_translation(text: str, sample: Sample) -> tuple[str, str | None]:
    """Clean the reply and return (question, rejection reason or None)."""
    q = text.strip().strip("`").strip()
    if "\n" in q:
        return q, "multi_line"
    if not 5 <= len(q) <= 500:
        return q, "length"
    if q.casefold() == sample.question.casefold():
        return q, "unchanged"
    if re.search(r"\w_\w", q) and not re.search(r"\w_\w", sample.question):
        return q, "column_name"
    for value in values_to_keep(sample.question, sample.gold_sql):
        if not has_word(q, value):
            return q, f"lost_value:{value}"
    return q, None


def translate_file(
    samples: list[Sample],
    raw_out: str | Path,
    out: str | Path,
    cfg: DataConfig,
    client: DeepSeekClient,
    limit: int | None = None,
    only_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Translate up to `limit` new samples. `raw_out` logs every reply (resumable); `out` is
    rebuilt from the accepted ones as train rows."""
    usable, clean = clean_samples(samples, cfg.db_root, drop_empty=cfg.drop_empty_train,
                                  timeout_s=cfg.timeout_s)
    by_id = {s.id: s for s in usable}
    raw = Path(raw_out)
    raw.parent.mkdir(parents=True, exist_ok=True)
    rows = ([json.loads(x) for x in raw.read_text(encoding="utf-8").splitlines() if x]
            if raw.exists() else [])
    done = {r["id"] for r in rows}
    wanted = None if only_ids is None else set(only_ids)
    todo = [s for s in usable if s.id not in done and (wanted is None or s.id in wanted)]
    pending = len(todo)
    stats: dict[str, Any] = {"usable": len(usable), "dropped": dict(clean.dropped),
                             "processed": 0, "rejected": {}, "stopped": None}
    with raw.open("a", encoding="utf-8", newline="\n") as f:
        for s in todo[:limit]:
            try:
                reply = client.chat(messages_for(s), purpose=f"translate:{s.id}", max_tokens=300,
                                    temperature=0.0)
            except BudgetExceeded as exc:
                stats["stopped"] = str(exc)
                break
            question, reason = check_translation(reply, s)
            row = {"id": s.id, "question_en": s.question, "question_vi": question,
                   "model": client.model, "rejected": reason}
            rows.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            stats["processed"] += 1
            if reason:
                kind = reason.split(":")[0]
                stats["rejected"][kind] = stats["rejected"].get(kind, 0) + 1
    accepted = [replace(by_id[r["id"]], question=r["question_vi"], translation_method=r["model"])
                for r in rows if not r["rejected"] and r["id"] in by_id]
    built, _ = build_rows(accepted, cfg, is_train=True)
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in built),
                         encoding="utf-8", newline="\n")
    stats["written"] = len(built)
    stats["remaining"] = pending - stats["processed"]
    stats["run_cost_usd"] = client.run_cost
    stats["total_spent_usd"] = client.ledger.spent(client.cfg.provider)
    return stats
