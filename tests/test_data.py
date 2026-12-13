"""Tests for dataset building (tiny databases created on the fly; no download needed)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

import vitinsql.data.normalize as normalize_module
from vitinsql.data import (
    DataConfig,
    LeakageError,
    assert_no_db_leakage,
    build_dataset,
    clean_samples,
    load_data_config,
    normalize_sql,
    normalize_verified,
    stats_markdown,
)
from vitinsql.eval import Sample

FIXTURES = Path(__file__).parent / "fixtures"


def _make_db(root: Path, db_id: str, script: str) -> Path:
    folder = root / "database" / db_id
    folder.mkdir(parents=True)
    path = folder / f"{db_id}.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript(script)
    conn.commit()
    conn.close()
    return path


@pytest.fixture()
def spider_root(tmp_path: Path) -> Path:
    """Two databases: `company` (has rows) and `shop` (empty table, like Spider's `geo`)."""
    root = tmp_path / "spider"
    _make_db(root, "company", (FIXTURES / "mini_company.sql").read_text(encoding="utf-8"))
    _make_db(root, "shop", "CREATE TABLE item (id INTEGER PRIMARY KEY, name TEXT);")
    return root


def _sample(i: int, db: str, sql: str, method: str = "human") -> Sample:
    return Sample(
        id=f"s{i}", db_id=db, question=f"câu hỏi {i}", gold_sql=sql,
        sql_class="SIMPLE", translation_method=method,
    )  # fmt: skip


# --- clean -------------------------------------------------------------------------------------


def test_clean_drops_by_reason(spider_root: Path) -> None:
    samples = [
        _sample(1, "company", "SELECT name FROM employee"),
        _sample(2, "company", "SELECT name FROM employee", method="gpt"),
        _sample(3, "company", "SELECT name FROM nope"),
        _sample(4, "shop", "SELECT name FROM item"),  # table exists but has no rows
        _sample(5, "company", "SELECT name FROM employee WHERE salary > 99999"),
    ]
    kept, stats = clean_samples(samples, spider_root / "database", exclude_methods=["gpt"])
    assert [s.id for s in kept] == ["s1"]
    assert stats.loaded == 5 and stats.kept == 1
    assert dict(stats.dropped) == {
        "excluded_method:gpt": 1,
        "gold_error:no_such_table": 1,
        "empty_result": 2,
    }


def test_clean_can_keep_empty_results(spider_root: Path) -> None:
    samples = [_sample(1, "shop", "SELECT name FROM item")]
    kept, stats = clean_samples(samples, spider_root / "database", drop_empty=False)
    assert len(kept) == 1 and not stats.dropped


# --- normalize ---------------------------------------------------------------------------------


def test_normalize_sql_unifies_style() -> None:
    assert normalize_sql("select count(*) from t where a  >  1 ;") == (
        "SELECT COUNT(*) FROM t WHERE a > 1"
    )
    assert normalize_sql("this is not sql ((") is None


def test_normalize_verified_statuses(spider_root: Path) -> None:
    db = spider_root / "database" / "company" / "company.sqlite"
    sql, status = normalize_verified("select name  from employee where salary  >  1400", db)
    assert (sql, status) == ("SELECT name FROM employee WHERE salary > 1400", "normalized")
    assert normalize_verified("SELECT name FROM employee", db) == (
        "SELECT name FROM employee",
        "unchanged",
    )


def test_normalize_verified_rejects_a_rewrite_that_changes_the_answer(
    spider_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = spider_root / "database" / "company" / "company.sqlite"
    monkeypatch.setattr(normalize_module, "normalize_sql", lambda _sql: "SELECT 1")
    original = "select name from employee"
    assert normalize_module.normalize_verified(original, db) == (original, "kept_original")


# --- leakage -----------------------------------------------------------------------------------


def test_leakage_detected_and_clean_case_passes() -> None:
    assert_no_db_leakage({"train": ["a", "b"]}, {"dev": ["c"], "ood": ["d"]})
    with pytest.raises(LeakageError, match=r"train and dev share db_id: \['b'\]"):
        assert_no_db_leakage({"train": ["a", "b"]}, {"dev": ["b", "c"]})


# --- config + end-to-end build -----------------------------------------------------------------


def test_config_rejects_unknown_keys(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("spider_root: x\nvispider_dir: y\noutput_dir: z\ndrop_emtpy_train: true\n")
    with pytest.raises(ValueError):
        load_data_config(bad)


def test_repo_config_loads() -> None:
    cfg = load_data_config(Path(__file__).parent.parent / "configs" / "data.yaml")
    assert cfg.exclude_translation_methods == ["gpt"]
    assert cfg.drop_empty_train and cfg.drop_empty_dev


def _write_json(path: Path, rows: list[dict]) -> None:
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _row(i: int, db: str, sql: str, method: str) -> dict:
    return {
        "id": f"x{i}", "db_id": db, "question": "q", "question_vi": f"câu {i}",
        "query": sql, "sql_class": "SIMPLE", "translation_method": method,
    }  # fmt: skip


@pytest.fixture()
def cfg(tmp_path: Path, spider_root: Path) -> DataConfig:
    vis = tmp_path / "vispider"
    vis.mkdir()
    _write_json(
        vis / "vispider_train.json",
        [
            _row(1, "company", "select name  from employee where salary  >  1400", "human"),
            _row(2, "company", "SELECT COUNT(*) FROM employee", "oss"),
            _row(3, "company", "SELECT name FROM employee", "gpt"),
            _row(4, "company", "SELECT name FROM nope", "oss"),
        ],
    )
    _write_json(
        vis / "vispider_dev.json",
        [
            _row(5, "shop", "SELECT name FROM item", "oss"),  # empty gold -> dropped
            _row(6, "shop", "SELECT COUNT(*) FROM item", "oss"),  # returns one row (0)
        ],
    )
    return DataConfig(spider_root=spider_root, vispider_dir=vis, output_dir=tmp_path / "out")


def test_build_dataset_end_to_end(cfg: DataConfig) -> None:
    stats = build_dataset(cfg)
    train = _read_jsonl(cfg.output_dir / "train.jsonl")
    dev = _read_jsonl(cfg.output_dir / "dev_in_domain.jsonl")

    assert [r["id"] for r in train] == ["x1", "x2"]  # gpt and broken SQL dropped
    assert train[0]["gold_sql"] == "SELECT name FROM employee WHERE salary > 1400"
    assert train[0]["original_sql"].startswith("select name  from")
    assert [m["role"] for m in train[0]["messages"]] == ["system", "user", "assistant"]
    assert "```sql\nSELECT name FROM employee WHERE salary > 1400\n```" in (
        train[0]["messages"][2]["content"]
    )
    assert "CREATE TABLE" in train[0]["messages"][1]["content"]

    assert [r["id"] for r in dev] == ["x6"]  # the empty-gold sample is dropped
    assert [m["role"] for m in dev[0]["messages"]] == ["system", "user"]
    assert dev[0]["gold_sql"] == dev[0]["original_sql"]  # eval gold is never rewritten

    assert stats["leakage_check"] == "passed"
    assert stats["splits"]["train"]["dropped"] == {
        "excluded_method:gpt": 1,
        "gold_error:no_such_table": 1,
    }
    assert stats["splits"]["dev_in_domain"]["dropped"] == {"empty_result": 1}
    assert "### train" in stats_markdown(stats)

    from datasets import load_from_disk

    hf = load_from_disk(str(cfg.output_dir / "hf"))
    assert (hf["train"].num_rows, hf["dev_in_domain"].num_rows) == (2, 1)


def test_build_fails_when_a_database_is_in_both_splits(cfg: DataConfig) -> None:
    vis = cfg.vispider_dir
    dev = json.loads((vis / "vispider_dev.json").read_text(encoding="utf-8"))
    dev.append(_row(7, "company", "SELECT name FROM employee", "oss"))  # company is a train db
    _write_json(vis / "vispider_dev.json", dev)
    with pytest.raises(LeakageError):
        build_dataset(cfg)


def test_processed_data_has_no_leakage_if_built() -> None:
    """On a machine where `vitinsql data build` was run, check the real output files."""
    out = Path(__file__).parent.parent / "data" / "processed"
    if not (out / "train.jsonl").exists():
        pytest.skip("data/processed not built (needs the Spider download)")

    def db_ids(name: str) -> list[str]:
        return [r["db_id"] for r in _read_jsonl(out / f"{name}.jsonl")]

    assert_no_db_leakage({"train": db_ids("train")}, {"dev_in_domain": db_ids("dev_in_domain")})
