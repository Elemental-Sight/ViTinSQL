"""New Vietnamese questions with SQL, written by DeepSeek on the Spider TRAIN databases.

SFT models are weakest on queries that join tables, and Spider train has few of them, so each call
asks for a handful of questions of one join shape on one database. A pair is kept only if

1. the SQL runs, has the asked shape, and its result is neither empty nor a lone 0/NULL,
2. every text value in the SQL is spelled out in the question,
3. the question and the SQL are not already in the train set,
4. (next step, `vitinsql data distill`) a second call that sees only the question gets the same
   result.

Eval databases never come through here: the caller passes the databases of the train file.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vitinsql.data.build import build_rows
from vitinsql.data.config import DataConfig
from vitinsql.data.rl import is_guessable
from vitinsql.db import execute_sql, load_schema, serialize_schema
from vitinsql.db.schema import Schema, quote_ident
from vitinsql.eval.dataset import Sample
from vitinsql.generate.translate import has_word
from vitinsql.llm.client import BudgetExceeded, DeepSeekClient
from vitinsql.train.data import read_jsonl

PER_CALL = 5
_MAX_RESULT_ROWS = 200
_QUOTED = re.compile(r"'((?:[^']|'')*)'")
_JOIN = re.compile(r"\bJOIN\b", re.IGNORECASE)


@dataclass(frozen=True)
class Shape:
    """One kind of query to ask for. `must` are regexes the SQL has to contain."""

    name: str
    sql_class: str
    ask: str
    must: tuple[str, ...] = ()
    joins: int = 1
    min_tables: int = 2


SHAPES = [
    Shape("join_top", "JOIN_ORDER",
          "nối bảng, gộp nhóm để đếm hoặc cộng, rồi sắp xếp để lấy cao nhất/thấp nhất hoặc top N",
          (r"\bGROUP\s+BY\b", r"\bORDER\s+BY\b")),
    Shape("join_sort", "JOIN_ORDER",
          "nối bảng rồi sắp xếp kết quả theo một cột của bảng này hoặc bảng kia (có thể có LIMIT)",
          (r"\bORDER\s+BY\b",)),
    Shape("join_many", "JOIN",
          "nối từ 3 bảng trở lên qua bảng trung gian, có điều kiện lọc", joins=2, min_tables=3),
    Shape("join_group", "GROUP_BY",
          "nối bảng rồi tính số lượng, tổng hoặc trung bình theo từng nhóm; trả về TÊN của nhóm "
          "chứ không trả về mã", (r"\bGROUP\s+BY\b",)),
    Shape("join_having", "GROUP_HAVING",
          "nối bảng, gộp nhóm, chỉ giữ nhóm thoả điều kiện trên số đếm/tổng/trung bình",
          (r"\bGROUP\s+BY\b", r"\bHAVING\b")),
    Shape("join_nested", "NESTED",
          "nối bảng kết hợp truy vấn con (so với trung bình, NOT IN, EXISTS...)",
          (r"\(\s*SELECT\b",)),
]

SYSTEM = f"""\
Bạn viết dữ liệu luyện cho mô hình chuyển câu hỏi tiếng Việt thành SQL (SQLite).
Dựa vào lược đồ database, hãy viết {PER_CALL} cặp câu hỏi và SQL theo dạng được yêu cầu.
Câu hỏi:
- Tiếng Việt tự nhiên, như người dùng thật hỏi; đổi cách hỏi giữa các câu.
- Chỉ có đúng một cách hiểu: nói rõ cần trả về thông tin gì, theo thứ tự nào, bao nhiêu kết quả.
- Ngắn gọn; CHỈ nói tới sắp xếp hay giới hạn số kết quả khi dạng câu yêu cầu điều đó.
- Trả về cả họ và tên thì hỏi "họ và tên"; trả về mã thì hỏi "mã"; trả về tên thì hỏi "tên".
- Không nhắc tên bảng, tên cột có dấu gạch dưới, hay SQL.
- Giá trị chữ dùng trong SQL phải có trong câu hỏi, chép đúng như trong database.
SQL:
- MỌI câu đều phải có JOIN thật sự cần thiết: thông tin hỏi tới nằm ở các bảng khác nhau (ví dụ \
đếm ở bảng này nhưng hiện tên lấy từ bảng kia).
- Chỉ trả về đúng các cột câu hỏi cần, theo thứ tự được nhắc tới.
- Chỉ dùng giá trị thấy trong các dòng mẫu, để kết quả không rỗng.
- Gộp nhóm theo khoá chính; dùng DISTINCT khi nối bảng làm lặp dòng.
- Đơn giản nhất có thể.
Chỉ trả về một mảng JSON: [{{"question": "...", "sql": "..."}}, ...]"""


def plan_jobs(tables: dict[str, int], n_calls: int, seed: int = 0) -> list[tuple[str, Shape]]:
    """`n_calls` (database, shape) pairs: shapes in turn, databases in a fixed random order.
    A longer plan starts with the shorter one, so a run can be extended later."""
    rng = random.Random(seed)
    queues: dict[str, list[str]] = {}
    jobs: list[tuple[str, Shape]] = []
    for i in range(n_calls):
        shape = SHAPES[i % len(SHAPES)]
        if not queues.get(shape.name):
            fits = sorted(db for db, n in tables.items() if n >= shape.min_tables)
            if not fits:
                raise ValueError(f"no database has {shape.min_tables} tables")
            queues[shape.name] = rng.sample(fits, len(fits))
        jobs.append((queues[shape.name].pop(), shape))
    return jobs


def count_filled_tables(schema: Schema) -> int:
    """Tables with at least one row; joins through empty tables return nothing."""
    return sum(
        bool(execute_sql(schema.db_path, f"SELECT 1 FROM {quote_ident(t.name)} LIMIT 1").rows)
        for t in schema.tables
    )


def parse_pairs(text: str) -> list[dict[str, str]]:
    """The JSON array in a reply (it may sit in a code fence); [] if there is none."""
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < start:
        return []
    try:
        items = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return []
    return [{"question": x["question"].strip(), "sql": x["sql"].strip().rstrip(";").strip()}
            for x in items
            if isinstance(x, dict) and isinstance(x.get("question"), str)
            and isinstance(x.get("sql"), str)]


def _norm(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip().rstrip(";").casefold()


def check_pair(pair: dict[str, str], shape: Shape, db: Path) -> str | None:
    """Why a pair is unusable, or None."""
    question, sql = pair["question"], pair["sql"]
    if not 10 <= len(question) <= 400 or "\n" in question:
        return "question_length"
    if re.search(r"\w_\w", question):
        return "column_name"
    if len(_JOIN.findall(sql)) < shape.joins or not all(
        re.search(p, sql, re.IGNORECASE) for p in shape.must
    ):
        return "wrong_shape"
    for value in _QUOTED.findall(sql):
        core = value.replace("''", "'").strip("% ")
        if core and not re.fullmatch(r"[\d\s:/.-]+", core) and not has_word(question, core):
            return "hidden_value"
    result = execute_sql(db, sql, max_rows=_MAX_RESULT_ROWS)
    if not result.ok:
        return f"sql_{result.error_type}"
    if is_guessable(result.rows):
        return "empty_result"
    return "too_many_rows" if result.truncated else None


def synth_file(
    train: str | Path,
    raw_out: str | Path,
    out: str | Path,
    cfg: DataConfig,
    client: DeepSeekClient,
    calls: int,
    max_db_mb: float = 50.0,
) -> dict[str, Any]:
    """Run the first `calls` jobs of the plan that `raw_out` does not hold yet, then rebuild `out`
    (train rows) from every kept pair."""
    train_rows = read_jsonl(train)
    schemas = {}
    for db in sorted({r["db_id"] for r in train_rows}):
        path = cfg.db_root / db / f"{db}.sqlite"
        if path.stat().st_size <= max_db_mb * 1e6:
            schemas[db] = load_schema(path)
    raw = Path(raw_out)
    raw.parent.mkdir(parents=True, exist_ok=True)
    log = read_jsonl(raw) if raw.exists() else []
    done = {r["job"] for r in log}
    stats: dict[str, Any] = {"calls": 0, "pairs": 0, "kept": 0, "rejected": {}, "stopped": None}
    questions = {(r["db_id"], r["question_vi"].casefold()) for r in train_rows}
    sqls = {(r["db_id"], _norm(r["gold_sql"])) for r in train_rows}
    for r in log:
        if not r["rejected"]:
            questions.add((r["db_id"], r["question"].casefold()))
            sqls.add((r["db_id"], _norm(r["sql"])))
    plan = plan_jobs({db: count_filled_tables(s) for db, s in schemas.items()}, calls)
    with raw.open("a", encoding="utf-8", newline="\n") as f:
        for i, (db, shape) in enumerate(plan):
            job = f"synth-{i:04d}"
            if job in done:
                continue
            text = serialize_schema(schemas[db], cfg.sample_rows)
            messages = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": f"{text}\n\nDạng câu cần viết: {shape.ask}."}]
            try:
                reply = client.chat(messages, purpose=job, max_tokens=1500, temperature=0.8)
            except BudgetExceeded as exc:
                stats["stopped"] = str(exc)
                break
            stats["calls"] += 1
            path = cfg.db_root / db / f"{db}.sqlite"
            pairs = parse_pairs(reply) or [{"question": "", "sql": ""}]
            for k, pair in enumerate(pairs[:PER_CALL], start=1):
                reason = check_pair(pair, shape, path)
                q_key, s_key = (db, pair["question"].casefold()), (db, _norm(pair["sql"]))
                if reason is None and (q_key in questions or s_key in sqls):
                    reason = "duplicate"
                if reason is None:
                    questions.add(q_key)
                    sqls.add(s_key)
                row = {"job": job, "id": f"{job}-{k}", "db_id": db, "shape": shape.name,
                       "sql_class": shape.sql_class, **pair, "model": client.model,
                       "rejected": reason}
                log.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                stats["pairs"] += 1
                stats["kept"] += reason is None
                if reason:
                    stats["rejected"][reason] = stats["rejected"].get(reason, 0) + 1
            f.flush()
    kept = [Sample(id=r["id"], db_id=r["db_id"], question=r["question"], gold_sql=r["sql"],
                   sql_class=r["sql_class"], translation_method=f"synthetic:{r['model']}")
            for r in log if not r["rejected"]]
    rows, _ = build_rows(kept, cfg, is_train=True)
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                         encoding="utf-8", newline="\n")
    stats["written"] = len(rows)
    stats["run_cost_usd"] = client.run_cost
    stats["total_spent_usd"] = client.ledger.spent(client.cfg.provider)
    return stats
