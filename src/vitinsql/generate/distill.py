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
import re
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
- A date written dd/mm/yyyy in the question has the day first.
- When the question wants rows meeting both of two conditions, either of them, or one but not \
the other, combine two SELECTs with INTERSECT, UNION or EXCEPT."""

_SET_OP = re.compile(r"\b(INTERSECT|UNION|EXCEPT)\b", re.IGNORECASE)


def set_ops(sql: str | None) -> set[str]:
    """The set operations a query uses (UNION ALL counts as UNION)."""
    return {m.upper() for m in _SET_OP.findall(sql or "")}


def acceptable(row: dict[str, Any]) -> bool:
    """A teacher answer may replace the gold one: same result, and it keeps the INTERSECT of the
    gold query. Most dev SET_OP items v2 lost against v1 were INTERSECT ones, after it trained on
    rewrites without it. EXCEPT and UNION may be rewritten: NOT IN / OR are good SQL too."""
    if not (row.get("teacher_match") and row.get("teacher_sql")):
        return False
    return "INTERSECT" not in set_ops(row["gold_sql"]) - set_ops(row["teacher_sql"])


def redo_ids(path: str | Path, dropped_only: bool = False) -> list[str]:
    """Ids of a distill file whose answer is not acceptable, to ask again (another teacher or
    new rules). `dropped_only`: just the ones with the right result but a dropped INTERSECT."""
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]
    return sorted(r["id"] for r in rows
                  if not acceptable(r) and (r["teacher_match"] or not dropped_only))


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
    pending = len(todo)
    if limit is not None:
        todo = todo[:limit]
    stats: dict[str, Any] = {"processed": 0, "match": 0, "acceptable": 0, "by_error": {},
                             "stopped": None}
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
            stats["acceptable"] += acceptable(row)
            if error is None:
                stats["match"] += 1
            else:
                stats["by_error"][error] = stats["by_error"].get(error, 0) + 1
    stats["remaining"] = pending - stats["processed"]
    stats["run_cost_usd"] = client.run_cost
    stats["total_spent_usd"] = client.ledger.spent(client.cfg.provider)
    return stats


def build_distilled(
    train: str | Path, distill: str | Path | list[str | Path], out: str | Path
) -> dict[str, int]:
    """The SFT v2 train file: same rows as `train`, with an acceptable teacher answer (see
    `acceptable`) where there is one, the gold SQL everywhere else. With several distill files
    the first acceptable answer in the given order wins. `answer_source` says which one."""
    files = distill if isinstance(distill, list) else [distill]
    teacher: dict[str, dict[str, Any]] = {}
    asked: set[str] = set()
    for path in files:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line:
                row = json.loads(line)
                asked.add(row["id"])
                if row["id"] not in teacher and acceptable(row):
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
            if t is not None:
                messages[-1]["content"] = format_answer(t["teacher_sql"])
                item["answer_sql"] = t["teacher_sql"]
                item["answer_source"] = f"teacher:{t['teacher_model']}"
                stats["teacher"] += 1
            else:
                item["answer_sql"] = item["gold_sql"]
                item["answer_source"] = "gold"
                stats["gold"] += 1
                stats["not_asked"] += item["id"] not in asked
            item["messages"] = messages
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
            stats["rows"] += 1
    return stats


def add_verified(
    base: str | Path, extra: str | Path, distill: str | Path, out: str | Path
) -> dict[str, int]:
    """Append to `base` (an SFT train file) the rows of `extra` that the teacher answered right.

    `extra` holds newly translated or generated questions. For those a wrong teacher answer may
    mean that the question itself is off, so, unlike in `build_distilled`, they are left out
    instead of falling back to the gold SQL.
    """
    rows = [json.loads(x) for x in Path(base).read_text(encoding="utf-8").splitlines() if x]
    n_base = len(rows)
    ids = {r["id"] for r in rows}
    asked = {(r["db_id"], r["question_vi"].casefold()) for r in rows}
    checked = {}
    for line in Path(distill).read_text(encoding="utf-8").splitlines():
        if line:
            t = json.loads(line)
            checked[t["id"]] = t
    stats = {"base": n_base, "added": 0, "not_verified": 0, "duplicate": 0}
    for line in Path(extra).read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        item = json.loads(line)
        if item["id"] in ids:
            raise ValueError(f"{item['id']} is already in {base}")
        t = checked.get(item["id"])
        if t is None or not acceptable(t):
            stats["not_verified"] += 1
            continue
        if t["gold_sql"] != item["gold_sql"]:
            raise ValueError(f"{item['id']}: distill file was made from another train file")
        key = (item["db_id"], item["question_vi"].casefold())
        if key in asked:
            stats["duplicate"] += 1
            continue
        asked.add(key)
        messages = [dict(m) for m in item["messages"]]
        messages[-1]["content"] = format_answer(t["teacher_sql"])
        rows.append({**item, "messages": messages, "answer_sql": t["teacher_sql"],
                     "answer_source": f"teacher:{t['teacher_model']}"})
        stats["added"] += 1
    stats["rows"] = len(rows)
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                         encoding="utf-8", newline="\n")
    return stats
