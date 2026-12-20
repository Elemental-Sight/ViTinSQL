"""Distillation teacher step, with a fake transport (no network, no API key)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from vitinsql.cli import app
from vitinsql.generate.distill import TEACHER_RULES, distill_file, pick_sample, teacher_messages
from vitinsql.llm.client import CostLedger, DeepSeekClient, DeepSeekConfig
from vitinsql.prompts import SYSTEM_PROMPT

USAGE = {"prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 100, "completion_tokens": 20}


def _cfg(stop_at: float = 1.80) -> DeepSeekConfig:
    return DeepSeekConfig(
        base_url="http://x", api_key_env="NOPE", models={"pro": "m"},
        pricing={"m": {"input_cache_hit": 0.1, "input_cache_miss": 1.0, "output": 2.0}},
        budget_usd=2.0, stop_at_usd=stop_at,
    )


def _setup(tmp_path: Path) -> tuple[Path, Path]:
    db_dir = tmp_path / "db" / "shop"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "shop.sqlite")
    con.execute("CREATE TABLE k (ten TEXT, tp TEXT)")
    con.executemany("INSERT INTO k VALUES (?, ?)",
                    [("An", "Huế"), ("Bình", "Huế"), ("Chi", "Vinh")])
    con.commit()
    con.close()
    rows = []
    for i, (q, sql) in enumerate([("Ai ở Huế?", "SELECT ten FROM k WHERE tp = 'Huế'"),
                                  ("Có bao nhiêu khách?", "SELECT COUNT(*) FROM k")]):
        rows.append({
            "id": f"spider-train-{i:05d}", "db_id": "shop", "gold_sql": sql, "sql_class": "X",
            "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                         {"role": "user", "content": f"### Question\n{q}"},
                         {"role": "assistant", "content": f"```sql\n{sql}\n```"}],
        })
    train = tmp_path / "train.jsonl"
    train.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                     encoding="utf-8")
    return train, tmp_path / "db"


def test_teacher_sees_the_student_prompt_plus_rules() -> None:
    sample = {"messages": [{"role": "system", "content": SYSTEM_PROMPT},
                           {"role": "user", "content": "q"},
                           {"role": "assistant", "content": "```sql\nSELECT 1\n```"}]}
    msgs = teacher_messages(sample)
    assert [m["role"] for m in msgs] == ["system", "user"]  # the gold answer is not shown
    assert msgs[0]["content"].startswith(SYSTEM_PROMPT) and TEACHER_RULES in msgs[0]["content"]
    assert sample["messages"][0]["content"] == SYSTEM_PROMPT  # input left unchanged


def test_pick_sample_is_fixed_and_seeded() -> None:
    ids = [f"x{i:02d}" for i in range(50)]
    assert pick_sample(ids, 10, seed=0) == pick_sample(list(reversed(ids)), 10, seed=0)
    assert pick_sample(ids, 10, seed=0) != pick_sample(ids, 10, seed=1)
    assert pick_sample(ids, 99) == ids


def test_distill_grades_and_resumes(tmp_path: Path) -> None:
    train, db_root = _setup(tmp_path)
    replies = iter(["```sql\nSELECT ten FROM k WHERE tp = 'Vinh'\n```",  # wrong rows
                    "```sql\nSELECT COUNT(ten) FROM k\n```"])          # same result: kept

    def send(model, messages, max_tokens, temperature):
        return next(replies), dict(USAGE)

    out = tmp_path / "out.jsonl"
    client = DeepSeekClient(_cfg(), model="pro", ledger=CostLedger(tmp_path / "l.jsonl"),
                            transport=send)
    stats = distill_file(train, out, db_root, client, limit=1)
    assert (stats["processed"], stats["match"], stats["remaining"]) == (1, 0, 1)
    stats = distill_file(train, out, db_root, client)  # resumes with the second question
    assert (stats["processed"], stats["match"], stats["remaining"]) == (1, 1, 0)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["teacher_match"] for r in rows] == [False, True]
    assert rows[0]["teacher_error"] is not None and rows[1]["teacher_error"] is None
    assert rows[1]["teacher_model"] == "m" and rows[1]["teacher_sql"] == "SELECT COUNT(ten) FROM k"


def test_distill_stops_at_the_budget(tmp_path: Path) -> None:
    train, db_root = _setup(tmp_path)
    calls: list[int] = []

    def send(model, messages, max_tokens, temperature):
        calls.append(1)
        return "```sql\nSELECT 1\n```", dict(USAGE)

    client = DeepSeekClient(_cfg(stop_at=0.0), model="pro",
                            ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    stats = distill_file(train, tmp_path / "out.jsonl", db_root, client)
    assert stats["stopped"] and stats["processed"] == 0 and calls == []


def test_cli_refuses_eval_files_and_needs_a_limit(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(app, ["data", "distill", "--model", "pro"])
    assert res.exit_code == 2
    for name in ("test_ood.jsonl", "dev.jsonl"):
        res = runner.invoke(app, ["data", "distill", "--model", "pro", "--limit", "1",
                                  "--in", str(tmp_path / name)])
        assert res.exit_code == 2
