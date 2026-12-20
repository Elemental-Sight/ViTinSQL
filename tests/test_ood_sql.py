from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from vitinsql.cli import app
from vitinsql.custom_dbs import build_all
from vitinsql.db import execute_sql
from vitinsql.generate.ood_sql import Template, build_ood_sql, display, instantiate, sql_literal
from vitinsql.generate.ood_templates import TEMPLATES

SQL_CLASSES = {
    "SIMPLE", "SELECT_WHERE", "AGG_ONLY", "GROUP_BY", "GROUP_HAVING",
    "ORDER_LIMIT", "JOIN", "JOIN_ORDER", "NESTED", "SET_OP",
}


@pytest.fixture(scope="module")
def db_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("custom_dbs")
    build_all(root)
    return root


@pytest.fixture(scope="module")
def built(db_root: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[dict, list[dict]]:
    out = tmp_path_factory.mktemp("ood") / "ood.jsonl"
    stats = build_ood_sql(db_root, out)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    return stats, rows


def test_templates_have_unique_ids_and_known_classes() -> None:
    ids = [t.tid for ts in TEMPLATES.values() for t in ts]
    assert len(ids) == len(set(ids))
    assert {t.sql_class for ts in TEMPLATES.values() for t in ts} == SQL_CLASSES


def test_every_template_keeps_at_least_one_instance(built: tuple[dict, list[dict]]) -> None:
    # A template that never survives is dead code: fix or remove it.
    _, rows = built
    kept = {r["template_id"] for r in rows}
    assert [t.tid for ts in TEMPLATES.values() for t in ts if t.tid not in kept] == []


def test_candidates_run_and_are_reviewable(
    built: tuple[dict, list[dict]], db_root: Path
) -> None:
    stats, rows = built
    assert stats["total"] == len(rows) > 0
    assert len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        res = execute_sql(db_root / r["db_id"] / f"{r['db_id']}.sqlite", r["gold_sql"])
        assert res.ok and 0 < len(res.rows) <= 30, r["id"]
        assert r["n_rows"] == len(res.rows)
        assert "{" not in r["question_vi"] and "{" not in r["gold_sql"], r["id"]
        assert r["translation_method"] == "template"


def test_build_is_deterministic(db_root: Path, tmp_path: Path) -> None:
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    build_ood_sql(db_root, a, seed=3)
    build_ood_sql(db_root, b, seed=3)
    assert a.read_bytes() == b.read_bytes()


def test_tied_top_k_is_dropped(tmp_path: Path) -> None:
    db = tmp_path / "t.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE p (ten TEXT, gia INTEGER)")
    con.executemany("INSERT INTO p VALUES (?, ?)", [("a", 9), ("b", 5), ("c", 5), ("d", 1)])
    con.commit()
    con.close()
    tied = Template("t2", "ORDER_LIMIT", "SELECT ten FROM p ORDER BY gia DESC LIMIT 2", "?",
                    tie_key="SELECT gia FROM p ORDER BY gia DESC")
    clear = Template("t1", "ORDER_LIMIT", "SELECT ten FROM p ORDER BY gia DESC LIMIT 1", "?",
                     tie_key="SELECT gia FROM p ORDER BY gia DESC")
    kept, dropped = instantiate("t", db, [tied, clear])
    assert [c.template_id for c in kept] == ["t1"]
    assert dropped["tie"] == 1


def test_slots_fill_sql_and_question(tmp_path: Path) -> None:
    db = tmp_path / "s.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE k (ten TEXT, tp TEXT)")
    con.executemany("INSERT INTO k VALUES (?, ?)", [("An", "Huế"), ("Bình", "Đà Nẵng")])
    con.commit()
    con.close()
    tpl = Template("s", "SELECT_WHERE", "SELECT ten FROM k WHERE tp = {tp}", "Ai ở {tp}?",
                   {"tp": "k.tp"})
    kept, _ = instantiate("s", db, [tpl], per_template=5)
    assert sorted(c.question_vi for c in kept) == ["Ai ở Huế?", "Ai ở Đà Nẵng?"]
    assert all(c.gold_sql.startswith("SELECT ten FROM k WHERE tp = '") for c in kept)


def test_literals_and_display() -> None:
    assert sql_literal("O'Neil") == "'O''Neil'"
    assert sql_literal(5) == "5"
    assert display(5000000) == "5.000.000"
    assert display(500) == "500"
    assert display("2025-07-03") == "03/07/2025"


def test_cli_ood_sql(db_root: Path, tmp_path: Path) -> None:
    out = tmp_path / "o.jsonl"
    result = CliRunner().invoke(
        app, ["data", "ood-sql", "--db-root", str(db_root), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "kept" in result.output and out.exists()
