"""Distillation teacher step, with a fake transport (no network, no API key)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from vitinsql.cli import app
from vitinsql.generate.distill import (
    TEACHER_RULES,
    acceptable,
    add_verified,
    build_distilled,
    distill_file,
    pick_sample,
    redo_ids,
    set_ops,
    teacher_messages,
)
from vitinsql.llm.client import CostLedger, DeepSeekClient, DeepSeekConfig
from vitinsql.prompts import SYSTEM_PROMPT
from vitinsql.train.config import load_sft_config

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


def test_build_distilled_uses_teacher_only_where_it_matched(tmp_path: Path) -> None:
    train, _ = _setup(tmp_path)
    rows = [json.loads(x) for x in train.read_text(encoding="utf-8").splitlines()]
    distill = tmp_path / "distill.jsonl"
    distill.write_text(json.dumps({
        "id": rows[1]["id"], "gold_sql": rows[1]["gold_sql"], "teacher_model": "m",
        "teacher_sql": "SELECT COUNT(ten) FROM k", "teacher_match": True,
    }) + "\n", encoding="utf-8")
    out = tmp_path / "v2.jsonl"
    stats = build_distilled(train, distill, out)
    assert stats == {"rows": 2, "teacher": 1, "gold": 1, "not_asked": 1}
    built = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert built[0]["messages"] == rows[0]["messages"] and built[0]["answer_source"] == "gold"
    assert built[1]["answer_source"] == "teacher:m"
    assert built[1]["messages"][-1]["content"] == "```sql\nSELECT COUNT(ten) FROM k\n```"
    assert built[1]["messages"][:-1] == rows[1]["messages"][:-1]  # same prompt
    assert built[1]["gold_sql"] == rows[1]["gold_sql"]  # gold kept for grading


def test_a_teacher_answer_must_keep_the_gold_set_operations() -> None:
    gold = "SELECT a FROM t WHERE x > 1 INTERSECT SELECT a FROM t WHERE x < 5"
    row = {"gold_sql": gold, "teacher_match": True, "teacher_sql": gold.lower()}
    assert set_ops(gold) == {"INTERSECT"} and acceptable(row)
    assert not acceptable({**row, "teacher_sql": "SELECT a FROM t WHERE x > 1 AND x < 5"})
    assert not acceptable({**row, "teacher_match": False})
    assert acceptable({"gold_sql": "SELECT a FROM t EXCEPT SELECT a FROM u", "teacher_match": True,
                       "teacher_sql": "SELECT a FROM t WHERE a NOT IN (SELECT a FROM u)"})


def test_dropped_only_skips_wrong_results(tmp_path: Path) -> None:
    gold = "SELECT a FROM t INTERSECT SELECT a FROM u"
    path = tmp_path / "d.jsonl"
    path.write_text("".join(json.dumps(
        {"id": i, "gold_sql": gold, "teacher_sql": "SELECT a FROM t", "teacher_match": m}) + "\n"
        for i, m in (("dropped", True), ("wrong", False))), encoding="utf-8")
    assert redo_ids(path) == ["dropped", "wrong"]
    assert redo_ids(path, dropped_only=True) == ["dropped"]


def test_redo_and_build_from_several_teachers(tmp_path: Path) -> None:
    train, _ = _setup(tmp_path)
    rows = [json.loads(x) for x in train.read_text(encoding="utf-8").splitlines()]
    first, second, out = (tmp_path / n for n in ("a.jsonl", "b.jsonl", "v21.jsonl"))
    first.write_text("".join(json.dumps(r) + "\n" for r in [
        {"id": rows[0]["id"], "gold_sql": rows[0]["gold_sql"], "teacher_model": "flash",
         "teacher_sql": "SELECT 1", "teacher_match": False},
        {"id": rows[1]["id"], "gold_sql": rows[1]["gold_sql"], "teacher_model": "flash",
         "teacher_sql": "SELECT COUNT(ten) FROM k", "teacher_match": True},
    ]), encoding="utf-8")
    assert redo_ids(first) == [rows[0]["id"]]
    second.write_text(json.dumps(
        {"id": rows[0]["id"], "gold_sql": rows[0]["gold_sql"], "teacher_model": "pro",
         "teacher_sql": "SELECT ten FROM k WHERE tp = 'Huế'", "teacher_match": True}) + "\n",
        encoding="utf-8")
    stats = build_distilled(train, [first, second], out)
    assert stats == {"rows": 2, "teacher": 2, "gold": 0, "not_asked": 0}
    built = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["answer_source"] for r in built] == ["teacher:pro", "teacher:flash"]


def test_sft_v2_config_differs_from_v1_only_in_data_and_output() -> None:
    v1 = load_sft_config("configs/sft.yaml").model_dump()
    v2 = load_sft_config("configs/sft_v2.yaml").model_dump()
    assert {k for k in v1 if v1[k] != v2[k]} == {"train_file", "output_dir"}
    assert v2["train_file"].name == "train_distill.jsonl"
    v21 = load_sft_config("configs/sft_v2_1.yaml").model_dump()
    assert {k for k in v1 if v1[k] != v21[k]} == {"train_file", "output_dir"}
    assert all(v21[k] != v2[k] for k in ("train_file", "output_dir"))  # never overwrites v2


def test_cli_refuses_eval_files_and_needs_a_limit(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(app, ["data", "distill", "--model", "pro"])
    assert res.exit_code == 2
    for name in ("test_ood.jsonl", "dev.jsonl"):
        res = runner.invoke(app, ["data", "distill", "--model", "pro", "--limit", "1",
                                  "--in", str(tmp_path / name)])
        assert res.exit_code == 2


def test_add_verified_keeps_only_right_and_new_questions(tmp_path: Path) -> None:
    def row(i: str, question: str) -> dict:
        return {"id": i, "db_id": "shop", "question_vi": question, "gold_sql": "SELECT 1",
                "messages": [{"role": "user", "content": question},
                             {"role": "assistant", "content": "gold"}]}

    def answer(i: str, match: bool) -> dict:
        return {"id": i, "gold_sql": "SELECT 1", "teacher_sql": "SELECT 1 AS x",
                "teacher_match": match, "teacher_model": "m"}

    def write(name: str, rows: list[dict]) -> Path:
        path = tmp_path / name
        path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        return path

    base = write("base.jsonl", [row("a", "Q1")])
    extra = write("extra.jsonl", [row("b", "Q2"), row("c", "Q3"), row("d", "q1"), row("e", "Q5")])
    checked = write("d.jsonl", [answer("b", True), answer("c", False), answer("d", True)])
    out = tmp_path / "out.jsonl"
    assert add_verified(base, extra, checked, out) == {
        "base": 1, "added": 1, "not_verified": 2, "duplicate": 1, "rows": 2}
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert rows[0] == row("a", "Q1")  # the base rows are untouched
    assert rows[1]["id"] == "b" and "SELECT 1 AS x" in rows[1]["messages"][-1]["content"]


def test_v3_configs_differ_only_in_data_and_output() -> None:
    v1 = load_sft_config("configs/sft.yaml").model_dump()
    for name in ("sft_v3", "sft_v3_1"):
        cfg = load_sft_config(f"configs/{name}.yaml").model_dump()
        assert {k for k in cfg if cfg[k] != v1[k]} == {"train_file", "output_dir"}
