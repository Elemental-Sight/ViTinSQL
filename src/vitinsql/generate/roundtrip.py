"""Round-trip check of rephrased `test_ood` questions: question -> SQL by a strong model -> grade.

If a strong model, given only the schema and the rephrased question, writes SQL whose result
matches the gold result, the question very likely kept its meaning. If not, either the question
drifted or the query is hard; the item is flagged so the owner reviews it first.

A miss is then sorted into `roundtrip_flag`:
- `ok`: exact match under the normal grader;
- `ok_lenient`: the model's result holds the gold columns plus extra columns (e.g. `SELECT *`),
  or the same rows with duplicates; the question was understood, only the grader is strict;
- `review`: anything else (wrong rows, error, empty): the owner should read this one first.

Flags are only a review aid. Items are never dropped because the model failed: that would keep
only questions LLMs find easy and inflate every score measured on `test_ood`.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

from vitinsql.db import execute_sql, load_schema, serialize_schema
from vitinsql.eval.compare import has_order_by, results_match
from vitinsql.eval.grader import grade
from vitinsql.llm.client import BudgetExceeded, DeepSeekClient
from vitinsql.prompts import build_messages, extract_sql


def lenient_match(pred_sql: str | None, gold_sql: str, db: Path, max_cols: int = 12) -> bool:
    """True if the prediction holds the gold answer up to extra columns or duplicate rows."""
    if not pred_sql:
        return False
    gold = execute_sql(db, gold_sql)
    pred = execute_sql(db, pred_sql)
    if not (gold.ok and pred.ok and gold.rows and pred.rows):
        return False
    ordered = has_order_by(gold_sql)
    gold_set = {tuple(r) for r in gold.rows}
    n_gold, n_pred = len(gold.rows[0]), len(pred.rows[0])
    if n_pred < n_gold or n_pred > max_cols:
        return False
    for cols in itertools.permutations(range(n_pred), n_gold):
        proj = [tuple(r[i] for i in cols) for r in pred.rows]
        if results_match(proj, gold.rows, ordered) or set(proj) == gold_set:
            return True
    return False


def flag_for(match: bool, pred_sql: str | None, gold_sql: str, db: Path) -> str:
    if match:
        return "ok"
    return "ok_lenient" if lenient_match(pred_sql, gold_sql, db) else "review"


def reflag_file(
    path: str | Path, db_root: str | Path, sql_file: str | Path | None = None
) -> dict[str, int]:
    """Re-grade the stored model SQL and recompute `roundtrip_flag` in place (no API call).

    With `sql_file` (the template candidates), `gold_sql` is first refreshed from it by
    `source_id`, so a fixed template does not need new paid calls.
    """
    file = Path(path)
    rows = [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines() if x]
    gold_by_source: dict[str, str] = {}
    if sql_file is not None:
        for line in Path(sql_file).read_text(encoding="utf-8").splitlines():
            if line:
                c = json.loads(line)
                gold_by_source[c["id"]] = c["gold_sql"]
    counts: dict[str, int] = {}
    for r in rows:
        db = Path(db_root) / r["db_id"] / f"{r['db_id']}.sqlite"
        r["gold_sql"] = gold_by_source.get(r.get("source_id", ""), r["gold_sql"])
        result = grade(r["roundtrip_sql"], r["gold_sql"], db)
        r["roundtrip_match"] = result.correct
        r["roundtrip_error"] = None if result.correct else (
            result.error_type.value if result.error_type else "unknown")
        r["roundtrip_flag"] = flag_for(r["roundtrip_match"], r["roundtrip_sql"], r["gold_sql"], db)
        counts[r["roundtrip_flag"]] = counts.get(r["roundtrip_flag"], 0) + 1
    file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8", newline="\n")
    return counts


def roundtrip_file(
    inp: str | Path,
    out: str | Path,
    db_root: str | Path,
    client: DeepSeekClient,
    limit: int | None = None,
    sample_rows: int = 3,
) -> dict[str, Any]:
    """Check up to `limit` new items of `inp` (rephrased JSONL) and append them to `out`."""
    items = [json.loads(x) for x in Path(inp).read_text(encoding="utf-8").splitlines() if x]
    out_path = Path(out)
    done: set[str] = set()
    if out_path.exists():
        # Keep a checked row only if its question is still the current one (a rephrasing may
        # have been asked again since); stale rows are dropped and checked again.
        current = {it["id"]: it for it in items}
        rows = [json.loads(x) for x in out_path.read_text(encoding="utf-8").splitlines() if x]
        fresh = []
        for r in rows:
            item = current.get(r["id"])
            if item is not None and item["question_vi"] == r["question_vi"]:
                # Same question: keep the check, refresh the other fields from the input.
                fresh.append({**item, **{k: v for k, v in r.items() if k.startswith("roundtrip")}})
        out_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in fresh),
                            encoding="utf-8", newline="\n")
        done = {r["id"] for r in fresh}
    todo = [it for it in items if it["id"] not in done]
    if limit is not None:
        todo = todo[:limit]
    schemas: dict[str, str] = {}
    stats: dict[str, Any] = {"processed": 0, "match": 0, "by_error": {}, "by_flag": {},
                             "stopped": None}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8", newline="\n") as f:
        for item in todo:
            db = Path(db_root) / item["db_id"] / f"{item['db_id']}.sqlite"
            if item["db_id"] not in schemas:
                schemas[item["db_id"]] = serialize_schema(load_schema(db), sample_rows)
            messages = build_messages(schemas[item["db_id"]], item["question_vi"])
            try:
                reply = client.chat(messages, purpose=f"ood_roundtrip:{item['id']}",
                                    max_tokens=600, temperature=0.0)
            except BudgetExceeded as exc:
                stats["stopped"] = str(exc)
                break
            sql = extract_sql(reply)
            result = grade(sql, item["gold_sql"], db)
            error = None
            if not result.correct:
                error = result.error_type.value if result.error_type else "unknown"
            row = dict(item)
            row["roundtrip_model"] = client.model
            row["roundtrip_sql"] = sql
            row["roundtrip_match"] = result.correct
            row["roundtrip_error"] = error
            flag = flag_for(result.correct, sql, item["gold_sql"], db)
            row["roundtrip_flag"] = flag
            stats["by_flag"][flag] = stats["by_flag"].get(flag, 0) + 1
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
