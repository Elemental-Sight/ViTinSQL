"""New join questions, with a fake transport (no network, no API key)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from test_distill import USAGE, _cfg
from vitinsql.data.config import DataConfig
from vitinsql.db import load_schema
from vitinsql.generate.synth import (
    SHAPES,
    check_pair,
    count_filled_tables,
    parse_pairs,
    plan_jobs,
    synth_file,
)
from vitinsql.llm.client import CostLedger, DeepSeekClient

TOP = next(s for s in SHAPES if s.name == "join_top")
GOOD = {
    "question": "Khách ở Huế nào có nhiều đơn hàng nhất?",
    "sql": "SELECT k.ten FROM k JOIN d ON d.k_id = k.id WHERE k.tp = 'Huế' "
           "GROUP BY k.id ORDER BY COUNT(*) DESC LIMIT 1",
}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "database" / "shop"
    folder.mkdir(parents=True)
    con = sqlite3.connect(folder / "shop.sqlite")
    con.executescript("CREATE TABLE k (id INTEGER PRIMARY KEY, ten TEXT, tp TEXT);"
                      "CREATE TABLE d (id INTEGER PRIMARY KEY, k_id INT REFERENCES k(id));"
                      "CREATE TABLE x (id INTEGER PRIMARY KEY);"
                      "INSERT INTO k VALUES (1, 'An', 'Huế'), (2, 'Bình', 'Vinh');"
                      "INSERT INTO d VALUES (1, 1), (2, 1), (3, 2);")
    con.close()
    return tmp_path


@pytest.mark.parametrize(("change", "reason"), [
    ({}, None),
    ({"question": "Khách nào có nhiều đơn hàng nhất?"}, "hidden_value"),
    ({"question": "Khách ở Huế nào có nhiều k_id nhất?"}, "column_name"),
    ({"sql": "SELECT ten FROM k WHERE tp = 'Huế'"}, "wrong_shape"),
    ({"sql": GOOD["sql"].replace("k.ten", "k.ten_x")}, "sql_no_such_column"),
    ({"sql": GOOD["sql"].replace("d.k_id = k.id", "d.k_id = k.id AND d.id > 99")}, "empty_result"),
])
def test_check_pair(root: Path, change: dict, reason: str | None) -> None:
    db = root / "database" / "shop" / "shop.sqlite"
    assert check_pair({**GOOD, **change}, TOP, db) == reason


def test_empty_tables_do_not_count(root: Path) -> None:
    schema = load_schema(root / "database" / "shop" / "shop.sqlite")
    assert (len(schema.tables), count_filled_tables(schema)) == (3, 2)


def test_parse_pairs() -> None:
    reply = json.dumps([{"question": " a ", "sql": "SELECT 1;"}, {"sql": 3}])
    fenced = f"```json\n{reply}\n```"
    assert parse_pairs(fenced) == [{"question": "a", "sql": "SELECT 1"}]
    assert parse_pairs("xin lỗi") == [] == parse_pairs("[{broken]")


def test_plan_is_stable_and_can_grow() -> None:
    tables = {f"db{i}": 1 + i % 4 for i in range(20)}
    short, long = plan_jobs(tables, 9), plan_jobs(tables, 60)
    assert long[:9] == short
    assert all(tables[db] >= shape.min_tables for db, shape in long)


def test_synth_file_keeps_good_pairs_and_resumes(root: Path) -> None:
    train = root / "train.jsonl"
    train.write_text(json.dumps({"db_id": "shop", "question_vi": "x", "gold_sql": "SELECT 1"}),
                     encoding="utf-8")
    calls = []

    def transport(model, messages, max_tokens, temperature):
        calls.append(messages)
        return json.dumps([GOOD, GOOD]), USAGE

    client = DeepSeekClient(_cfg(), model="pro", ledger=CostLedger(root / "l.jsonl"),
                            transport=transport)
    cfg = DataConfig(spider_root=root, vispider_dir=root, output_dir=root)
    raw, out = root / "raw.jsonl", root / "out.jsonl"
    stats = synth_file(train, raw, out, cfg, client, calls=1)
    assert (stats["pairs"], stats["kept"], stats["rejected"]) == (2, 1, {"duplicate": 1})
    again = synth_file(train, raw, out, cfg, client, calls=1)
    assert (again["calls"], again["written"], len(calls)) == (0, 1, 1)
    row = json.loads(out.read_text(encoding="utf-8"))
    assert (row["sql_class"], row["translation_method"]) == ("JOIN_ORDER", "synthetic:m")
