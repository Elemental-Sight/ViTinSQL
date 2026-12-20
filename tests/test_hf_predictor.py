from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from vitinsql.eval import Sample, run_eval
from vitinsql.eval.hf_predictor import (
    dict_predictor,
    load_prompts,
    predict_all,
    prompt_only,
    stop_token_ids,
)


class _Cfg:
    def __init__(self, **kw: object) -> None:
        self.__dict__.update(kw)


class _Tok:
    """Qwen3.5-like tokenizer: eos is <|im_end|> (248046), <|endoftext|> is 248044."""

    eos_token_id = 248046
    unk_token_id = None

    def convert_tokens_to_ids(self, token: str) -> int:
        return {"<|im_end|>": 248046, "<|endoftext|>": 248044}[token]


def test_stop_token_ids_include_chat_end_and_config_eos() -> None:
    # Multimodal Qwen3.5: no generation_config file, eos only in text_config.
    model = _Cfg(generation_config=_Cfg(eos_token_id=None),
                 config=_Cfg(text_config=_Cfg(eos_token_id=248044)))
    assert stop_token_ids(model, _Tok()) == [248044, 248046]
    # A processor wrapping the tokenizer, eos given as a list.
    proc = _Cfg(tokenizer=_Tok())
    model = _Cfg(generation_config=_Cfg(eos_token_id=[248044, 1]), config=_Cfg())
    assert stop_token_ids(model, proc) == [1, 248044, 248046]


def _msgs(q: str, answer: str | None = None) -> list[dict[str, str]]:
    m = [{"role": "system", "content": "s"}, {"role": "user", "content": q}]
    if answer is not None:
        m.append({"role": "assistant", "content": answer})
    return m


def _sample(sid: str) -> Sample:
    return Sample(
        id=sid, db_id="d", question="q", gold_sql="SELECT x FROM t",
        sql_class=None, translation_method=None,
    )


def test_prompt_only_cuts_the_assistant_turn() -> None:
    assert prompt_only(_msgs("q", "```sql\nSELECT 1\n```")) == _msgs("q")
    assert prompt_only(_msgs("q")) == _msgs("q")  # dev rows are already prompt-only


def test_load_prompts_reads_ids_and_messages(tmp_path: Path) -> None:
    p = tmp_path / "dev.jsonl"
    rows = [{"id": "a", "messages": _msgs("qa")}, {"id": "b", "messages": _msgs("qb", "x")}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert load_prompts(str(p)) == {"a": _msgs("qa"), "b": _msgs("qb")}


def test_predict_all_batches_and_extracts_sql() -> None:
    prompts = {"short": _msgs("a"), "long": _msgs("a" * 50), "mid": _msgs("a" * 10)}
    calls: list[list[str]] = []

    def generate(texts):
        calls.append(list(texts))
        return ["```sql\nSELECT 1\n```" if "aaaaaaaaaa" in t else "no sql here" for t in texts]

    out = predict_all(prompts, lambda m: m[-1]["content"], generate, batch_size=2)
    assert [len(c) for c in calls] == [2, 1]  # 3 prompts, batch of 2
    assert calls[0][0] == "a" * 50  # longest first
    assert out["long"] == "SELECT 1"
    assert out["mid"] == "SELECT 1"
    assert out["short"] is None  # nothing extractable -> None, not an exception


def test_predict_all_rejects_wrong_output_count() -> None:
    prompts = {"a": _msgs("a"), "b": _msgs("b")}
    with pytest.raises(ValueError):
        predict_all(prompts, lambda m: "t", lambda t: ["x"], batch_size=2)


def test_dict_predictor_missing_id_is_none() -> None:
    predict = dict_predictor({"a": "SELECT 1"})
    assert predict(_sample("a")) == "SELECT 1"
    assert predict(_sample("zzz")) is None


def test_run_eval_accepts_dict_predictor(tmp_path: Path) -> None:
    db_dir = tmp_path / "d"
    db_dir.mkdir()
    con = sqlite3.connect(db_dir / "d.sqlite")
    con.execute("CREATE TABLE t (x INTEGER)")
    con.execute("INSERT INTO t VALUES (1)")
    con.commit()
    con.close()
    predict = dict_predictor({"ok": "SELECT x FROM t", "bad": None})
    report = run_eval([_sample("ok"), _sample("bad")], predict, tmp_path, model="stub")
    assert (report.n, report.n_correct) == (2, 1)


def test_load_processed_samples_reads_the_real_dev_format(tmp_path: Path) -> None:
    from vitinsql.eval import load_processed_samples

    row = {
        "id": "spider-dev-00001", "db_id": "d", "question_vi": "Bao nhiêu?",
        "gold_sql": "SELECT 1", "sql_class": "AGG_ONLY", "translation_method": "oss",
        "messages": [],
    }
    p = tmp_path / "dev.jsonl"
    p.write_text(json.dumps(row, ensure_ascii=False) + "\n\n", encoding="utf-8")
    [s] = load_processed_samples(p)
    assert (s.id, s.question, s.gold_sql, s.sql_class) == (
        "spider-dev-00001", "Bao nhiêu?", "SELECT 1", "AGG_ONLY",
    )
