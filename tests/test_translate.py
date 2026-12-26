"""Translating Spider questions again, with a fake transport (no network, no API key)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_distill import USAGE, _cfg, _setup
from vitinsql.data.config import DataConfig
from vitinsql.eval.dataset import Sample
from vitinsql.generate.translate import (
    check_translation,
    load_english,
    messages_for,
    translate_file,
    values_to_keep,
)
from vitinsql.llm.client import CostLedger, DeepSeekClient


def _sample(question: str = "Who lives in Huế?", sql: str = "SELECT ten FROM k WHERE tp = 'Huế'",
            sid: str = "a") -> Sample:
    return Sample(id=sid, db_id="shop", question=question, gold_sql=sql, sql_class="X",
                  translation_method="gpt")


def test_the_gpt_translation_is_never_read(tmp_path: Path) -> None:
    item = {"id": "a", "db_id": "shop", "question": "Who?", "question_vi": "BẢN DỊCH GPT",
            "query": "SELECT 1", "translation_method": "gpt"}
    path = tmp_path / "v.json"
    path.write_text(json.dumps([item, {**item, "id": "b", "translation_method": "oss"}]),
                    encoding="utf-8")
    samples = load_english(path)
    assert [s.id for s in samples] == ["a"]
    assert "GPT" not in str(messages_for(samples[0]))


def test_values_to_keep_only_those_the_question_names() -> None:
    sql = "SELECT a FROM t WHERE b = 'Bob' AND c LIKE \"%left%\" AND d = 'F'"
    assert values_to_keep("Is bob on the left side, among women?", sql) == ["Bob", "left"]


@pytest.mark.parametrize(("reply", "reason"), [
    ("Ai sống ở Huế?", None),
    ("Ai sống ở đó?", "lost_value:Huế"),
    ("Ai có thanh_pho là Huế?", "column_name"),
    ("Who lives in Huế?", "unchanged"),
    ("Ai sống ở Huế?\nGiải thích", "multi_line"),
    ("Ai", "length"),
])
def test_check_translation(reply: str, reason: str | None) -> None:
    assert check_translation(reply, _sample())[1] == reason


def test_translate_file_builds_train_rows_and_resumes(tmp_path: Path) -> None:
    _, db_root = _setup(tmp_path)
    db_root.rename(tmp_path / "database")
    cfg = DataConfig(spider_root=tmp_path, vispider_dir=tmp_path, output_dir=tmp_path)
    samples = [_sample(), _sample("How many customers?", "SELECT COUNT(*) FROM k", "b"),
               _sample("Nobody?", "SELECT ten FROM k WHERE tp = 'X'", "empty")]
    calls: list[str] = []

    def transport(model, messages, max_tokens, temperature):
        calls.append(messages[-1]["content"])
        return ("Ai sống ở Huế?" if "Huế" in calls[-1] else "Có bao nhiêu khách hàng?"), USAGE

    client = DeepSeekClient(_cfg(), model="pro", ledger=CostLedger(tmp_path / "l.jsonl"),
                            transport=transport)
    raw, out = tmp_path / "raw.jsonl", tmp_path / "extra.jsonl"
    first = translate_file(samples, raw, out, cfg, client, limit=1)
    assert (first["usable"], first["processed"], first["remaining"]) == (2, 1, 1)
    second = translate_file(samples, raw, out, cfg, client)
    assert (second["processed"], second["written"], len(calls)) == (1, 2, 2)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["question_vi"] == "Ai sống ở Huế?"
    assert rows[0]["translation_method"] == "m"  # the model that translated it, not gpt
    assert [m["role"] for m in rows[0]["messages"]] == ["system", "user", "assistant"]
    assert "Ai sống ở Huế?" in rows[0]["messages"][1]["content"]
