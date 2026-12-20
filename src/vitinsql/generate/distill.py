"""Teacher SQL for distillation: DeepSeek answers the train questions, the grader filters.

For every train sample the teacher gets the very prompt the student is trained on (schema, then
question), with extra rules in the system message that target the habits SFT v1 learned from
Spider's gold SQL: extra or reordered columns, missing DISTINCT, guessed ids, T-SQL literals. The
teacher's SQL is graded against the gold result with the normal grader; only a match may later
replace the gold SQL as the training answer, so the teacher can change the style but never the
answer.

Only train data goes through here (`data/processed/train.jsonl`); eval data never does.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from vitinsql.eval.grader import grade
from vitinsql.eval.hf_predictor import prompt_only
from vitinsql.llm.client import BudgetExceeded, DeepSeekClient
from vitinsql.prompts import extract_sql, format_answer

TEACHER_RULES = """Rules for the query:
- Use only SQLite syntax: plain 'text' literals (never N'...'), LIMIT instead of TOP.
- Select only the columns the question asks for, in the order the question mentions them; do \
not add id columns or SELECT * unless asked.
- Use DISTINCT when joins can repeat a row the question wants once.
- Write text values exactly as they appear in the sample rows; never guess an id, join to the \
table that holds the name instead.
- Keep the query as simple as the question allows; use short table aliases only when needed.
- A date written dd/mm/yyyy in the question has the day first."""


def teacher_messages(sample: dict[str, Any]) -> list[dict[str, str]]:
    """The student's prompt for `sample`, with the teacher rules added to the system message."""
    messages = [dict(m) for m in prompt_only(sample["messages"])]
    if messages and messages[0]["role"] == "system":
        messages[0]["content"] = messages[0]["content"] + "\n\n" + TEACHER_RULES
    else:
        messages.insert(0, {"role": "system", "content": TEACHER_RULES})
    return messages


def pick_sample(ids: list[str], n: int, seed: int = 0) -> list[str]:
    """A fixed random subset, so two teachers can be compared on the same questions."""
    if n >= len(ids):
        return list(ids)
    return sorted(random.Random(seed).sample(sorted(ids), n))


def distill_file(
    inp: str | Path,
    out: str | Path,
    db_root: str | Path,
    client: DeepSeekClient,
    limit: int | None = None,
    only_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Ask the teacher for up to `limit` new samples of `inp`, grade them, append to `out`."""
    items = [json.loads(x) for x in Path(inp).read_text(encoding="utf-8").splitlines() if x]
    if only_ids is not None:
        wanted = set(only_ids)
        items = [it for it in items if it["id"] in wanted]
    out_path = Path(out)
    done: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line:
                done.add(json.loads(line)["id"])
    todo = [it for it in items if it["id"] not in done]
    if limit is not None:
        todo = todo[:limit]
    stats: dict[str, Any] = {"processed": 0, "match": 0, "by_error": {}, "stopped": None}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8", newline="\n") as f:
        for item in todo:
            db = Path(db_root) / item["db_id"] / f"{item['db_id']}.sqlite"
            try:
                reply = client.chat(teacher_messages(item), purpose=f"distill:{item['id']}",
                                    max_tokens=400, temperature=0.0)
            except BudgetExceeded as exc:
                stats["stopped"] = str(exc)
                break
            sql = extract_sql(reply)
            result = grade(sql, item["gold_sql"], db)
            error = None if result.correct else (
                result.error_type.value if result.error_type else "unknown")
            row = {
                "id": item["id"],
                "db_id": item["db_id"],
                "sql_class": item.get("sql_class"),
                "gold_sql": item["gold_sql"],
                "teacher_model": client.model,
                "teacher_sql": sql,
                "teacher_match": result.correct,
                "teacher_error": error,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            stats["processed"] += 1
            if error is None:
                stats["match"] += 1
            else:
                stats["by_error"][error] = stats["by_error"].get(error, 0) + 1
    stats["remaining"] = len(items) - len(done) - stats["processed"]
    stats["run_cost_usd"] = client.run_cost
    stats["total_spent_usd"] = client.ledger.spent(client.cfg.provider)
    return stats


def build_distilled(train: str | Path, distill: str | Path, out: str | Path) -> dict[str, int]:
    """The SFT v2 train file: same rows as `train`, with the teacher's SQL as the answer where it
    matched the gold result, the gold SQL everywhere else. `answer_source` says which one."""
    teacher: dict[str, dict[str, Any]] = {}
    for line in Path(distill).read_text(encoding="utf-8").splitlines():
        if line:
            row = json.loads(line)
            teacher[row["id"]] = row
    stats = {"rows": 0, "teacher": 0, "gold": 0, "not_asked": 0}
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        for line in Path(train).read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            item = json.loads(line)
            t = teacher.get(item["id"])
            if t is not None and t["gold_sql"] != item["gold_sql"]:
                raise ValueError(f"{item['id']}: distill file was made from another train file")
            messages = [dict(m) for m in item["messages"]]
            if messages[-1]["role"] != "assistant":
                raise ValueError(f"{item['id']}: last message is not the answer")
            if t is not None and t["teacher_match"] and t["teacher_sql"]:
                messages[-1]["content"] = format_answer(t["teacher_sql"])
                item["answer_sql"] = t["teacher_sql"]
                item["answer_source"] = f"teacher:{t['teacher_model']}"
                stats["teacher"] += 1
            else:
                item["answer_sql"] = item["gold_sql"]
                item["answer_source"] = "gold"
                stats["gold"] += 1
                stats["not_asked"] += t is None
            item["messages"] = messages
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
            stats["rows"] += 1
    return stats
