from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from vitinsql.generate.rephrase import check_rephrase, rephrase_file
from vitinsql.llm.client import (
    CostLedger,
    DeepSeekClient,
    DeepSeekConfig,
    call_cost,
    flatten_usage,
    is_peak,
    load_deepseek_config,
    load_provider_config,
)

SUNDAY = datetime(2026, 12, 20, 3, 0, tzinfo=UTC)
MONDAY_PEAK = datetime(2026, 12, 21, 2, 0, tzinfo=UTC)


def _cfg(stop_at: float = 1.80) -> DeepSeekConfig:
    return DeepSeekConfig(
        base_url="http://x", api_key_env="NOPE", models={"flash": "m"},
        pricing={"m": {"input_cache_hit": 0.1, "input_cache_miss": 1.0, "output": 2.0}},
        offpeak_discount=0.5, peak_hours_utc=[(1, 4), (6, 10)],
        budget_usd=2.0, stop_at_usd=stop_at,
    )


def _fake(reply: str, usage: dict[str, int] | None = None):
    calls: list[list[dict[str, str]]] = []

    def send(model, messages, max_tokens, temperature):
        calls.append(messages)
        return reply, usage or {"prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 1000,
                                "completion_tokens": 500}
    return send, calls


def test_real_config_has_verified_prices() -> None:
    cfg = load_deepseek_config("configs/providers.yaml")
    assert cfg.model_id("flash") == "deepseek-flash"
    with pytest.raises(ValueError):
        cfg.model_id("not-a-model")


def test_committed_config_has_no_budget() -> None:
    import yaml

    raw = yaml.safe_load(Path("configs/providers.yaml").read_text(encoding="utf-8"))
    for provider in ("deepseek", "openai"):
        assert not {"budget_usd", "stop_at_usd"} & set(raw[provider])


def test_budget_comes_from_the_local_file(tmp_path: Path) -> None:
    budget = tmp_path / "budget.yaml"
    budget.write_text("openai:\n  budget_usd: 2.0\n  stop_at_usd: 1.5\n", encoding="utf-8")
    cfg = load_provider_config("openai", "configs/providers.yaml", budget_path=budget)
    assert (cfg.budget_usd, cfg.stop_at_usd) == (2.0, 1.5)
    # The DeepSeek entry is missing there: no budget, so no paid call is made.
    cfg = load_provider_config("deepseek", "configs/providers.yaml", budget_path=budget)
    assert cfg.stop_at_usd is None
    send, calls = _fake("x")
    client = DeepSeekClient(cfg, ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    from vitinsql.llm.client import BudgetExceeded

    with pytest.raises(BudgetExceeded, match="budget.local.yaml"):
        client.chat([{"role": "user", "content": "hi"}], purpose="t")
    assert calls == []


def test_peak_windows() -> None:
    assert is_peak(MONDAY_PEAK, [(1, 4), (6, 10)])
    assert not is_peak(SUNDAY, [(1, 4), (6, 10)])  # weekends are off-peak
    assert not is_peak(datetime(2026, 12, 21, 4, 0, tzinfo=UTC), [(1, 4)])  # end is exclusive


def test_call_cost_uses_cache_split_and_offpeak() -> None:
    usage = {"prompt_cache_hit_tokens": 1_000_000, "prompt_cache_miss_tokens": 1_000_000,
             "completion_tokens": 1_000_000}
    assert call_cost(_cfg(), "m", usage, peak=True) == pytest.approx(3.1)
    assert call_cost(_cfg(), "m", usage, peak=False) == pytest.approx(1.55)


def test_client_records_every_call(tmp_path: Path) -> None:
    send, _ = _fake("Câu trả lời")
    ledger = CostLedger(tmp_path / "ledger.jsonl")
    client = DeepSeekClient(_cfg(), ledger=ledger, transport=send, clock=lambda: MONDAY_PEAK)
    assert client.chat([{"role": "user", "content": "hi"}], purpose="t") == "Câu trả lời"
    entry = json.loads(ledger.path.read_text(encoding="utf-8"))
    assert entry["peak"] is True and entry["purpose"] == "t"
    assert entry["cost_usd"] == pytest.approx(0.002)  # 1000 * 1.0 + 500 * 2.0 per 1M
    assert ledger.spent() == pytest.approx(client.run_cost)
    assert "key" not in json.dumps(entry).lower()


def test_budget_stops_before_the_call(tmp_path: Path) -> None:
    ledger = CostLedger(tmp_path / "ledger.jsonl")
    ledger.record({"cost_usd": 1.79999})
    send, calls = _fake("x")
    client = DeepSeekClient(_cfg(stop_at=1.80), ledger=ledger, transport=send)
    from vitinsql.llm.client import BudgetExceeded

    with pytest.raises(BudgetExceeded):
        client.chat([{"role": "user", "content": "hi"}], purpose="t")
    assert calls == []  # nothing was sent


def test_each_provider_has_its_own_budget(tmp_path: Path) -> None:
    ledger = CostLedger(tmp_path / "ledger.jsonl")
    ledger.record({"provider": "openai", "cost_usd": 1.79})
    ledger.record({"cost_usd": 0.01})  # old entries have no provider: DeepSeek
    assert ledger.spent("deepseek") == pytest.approx(0.01)
    assert ledger.spent("openai") == pytest.approx(1.79)
    assert ledger.spent() == pytest.approx(1.80)
    send, calls = _fake("x")
    DeepSeekClient(_cfg(stop_at=1.80), ledger=ledger, transport=send).chat(
        [{"role": "user", "content": "hi"}], purpose="t")  # OpenAI spend does not block it
    assert len(calls) == 1
    entry = json.loads(ledger.path.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["provider"] == "deepseek"


def test_openai_config_and_usage() -> None:
    cfg = load_provider_config("openai", "configs/providers.yaml")
    assert cfg.provider == "openai" and cfg.model_id("luna") == "gpt-6-luna"
    assert cfg.max_tokens_param == "max_completion_tokens" and not cfg.send_temperature
    assert load_deepseek_config("configs/providers.yaml").extra_body == {
        "thinking": {"type": "disabled"}}
    with pytest.raises(ValueError):
        load_provider_config("groq", "configs/providers.yaml")  # no budget: not a paid provider
    usage = {"prompt_tokens": 1000, "completion_tokens": 50,
             "prompt_tokens_details": {"cached_tokens": 600}}
    flat = flatten_usage(usage)
    assert flat == {"prompt_tokens": 1000, "completion_tokens": 50,
                    "prompt_cache_hit_tokens": 600}
    # 600 cached + 400 uncached input, 50 output, no off-peak discount.
    assert call_cost(cfg, "gpt-6-luna", flat, peak=False) == pytest.approx(
        (600 * 0.01 + 400 * 0.10 + 50 * 0.50) / 1e6)


ITEM = {"id": "ood-x-001", "db_id": "x", "gold_sql": "SELECT ho_ten FROM k WHERE tp = 'Huế'",
        "question_vi": "Những khách hàng nào sống ở Huế?", "slot_text": {"tp": "Huế"}}


def test_check_rephrase() -> None:
    assert check_rephrase("“Ai đang sống ở Huế vậy?”", ITEM) == ("Ai đang sống ở Huế vậy?", None)
    assert check_rephrase("Ai sống ở miền Trung?", ITEM)[1] == "lost_value:Huế"
    assert check_rephrase("Những khách hàng nào sống ở Huế?", ITEM)[1] == "unchanged"
    assert check_rephrase("Ai ở Huế?\nVà ai nữa?", ITEM)[1] == "multi_line"


def _write_items(path: Path, n: int) -> None:
    rows = [dict(ITEM, id=f"ood-x-{i:03d}") for i in range(n)]
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8")


def test_rephrase_file_limit_resume_and_sql_untouched(tmp_path: Path) -> None:
    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 3)
    send, calls = _fake("Ai đang sống ở Huế vậy?")
    client = DeepSeekClient(_cfg(), ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    first = rephrase_file(inp, out, client, limit=2)
    assert (first["processed"], first["accepted"], first["remaining"]) == (2, 2, 1)
    second = rephrase_file(inp, out, client)
    assert (second["processed"], second["remaining"]) == (1, 0)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 3 and len(calls) == 3
    assert [r["id"] for r in rows] == ["ood-x-000-v1", "ood-x-001-v1", "ood-x-002-v1"]
    for r in rows:
        assert r["gold_sql"] == ITEM["gold_sql"]
        assert r["question_template"] == ITEM["question_vi"]
        assert r["question_vi"] == "Ai đang sống ở Huế vậy?"
        assert r["translation_method"] == "m-rephrase"


def test_rejected_rephrase_keeps_template(tmp_path: Path) -> None:
    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 1)
    send, _ = _fake("Ai sống ở miền Trung?")
    client = DeepSeekClient(_cfg(), ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    stats = rephrase_file(inp, out, client)
    row = json.loads(out.read_text(encoding="utf-8"))
    assert stats["rejected"] == {"lost_value": 1}
    assert row["question_vi"] == ITEM["question_vi"]
    assert row["rephrase_status"] == "rejected:lost_value:Huế"
    assert "translation_method" not in row or row["translation_method"] != "m-rephrase"


def test_variants_get_distinct_ids_styles_and_no_duplicates(tmp_path: Path) -> None:
    from vitinsql.generate.rephrase import style_for

    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 1)
    send, calls = _fake("Ai đang sống ở Huế vậy?")  # same reply twice
    client = DeepSeekClient(_cfg(), ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    stats = rephrase_file(inp, out, client, variants=2)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["ood-x-000-v1", "ood-x-000-v2"]
    assert {r["source_id"] for r in rows} == {"ood-x-000"}
    assert style_for("ood-x-000", 1) != style_for("ood-x-000", 2)
    assert "Giọng văn: " + style_for("ood-x-000", 2) in calls[1][1]["content"]
    assert stats["rejected"] == {"duplicate": 1} and stats["remaining"] == 0


def test_roundtrip_flags_but_never_drops(tmp_path: Path) -> None:
    import sqlite3

    from vitinsql.generate.roundtrip import roundtrip_file

    db_dir = tmp_path / "dbs" / "x"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "x.sqlite")
    con.execute("CREATE TABLE k (ho_ten TEXT, tp TEXT)")
    con.executemany("INSERT INTO k VALUES (?, ?)", [("An", "Huế"), ("Bình", "Vinh")])
    con.commit()
    con.close()
    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 2)
    replies = iter(["```sql\nSELECT ho_ten FROM k WHERE tp = 'Huế'\n```",
                    "```sql\nSELECT ho_ten FROM k\n```"])

    def send(model, messages, max_tokens, temperature):
        assert "CREATE TABLE" in messages[1]["content"]  # the schema is in the prompt
        return next(replies), {"prompt_cache_miss_tokens": 10, "completion_tokens": 5}

    client = DeepSeekClient(_cfg(), ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    stats = roundtrip_file(inp, out, tmp_path / "dbs", client)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["roundtrip_match"] for r in rows] == [True, False]
    assert rows[1]["roundtrip_error"] == "wrong_result"
    assert stats["match"] == 1 and stats["processed"] == 2  # both kept in the output


def test_lenient_match_and_date_prefix(tmp_path: Path) -> None:
    import sqlite3

    from vitinsql.generate.roundtrip import flag_for

    db = tmp_path / "x.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE k (ma INTEGER, ho_ten TEXT, tp TEXT)")
    con.executemany("INSERT INTO k VALUES (?, ?, ?)", [(1, "An", "Huế"), (2, "Bình", "Vinh")])
    con.commit()
    con.close()
    gold = "SELECT ho_ten FROM k WHERE tp = 'Huế'"
    assert flag_for(True, gold, gold, db) == "ok"
    assert flag_for(False, "SELECT * FROM k WHERE tp = 'Huế'", gold, db) == "ok_lenient"
    assert flag_for(False, "SELECT ho_ten FROM k", gold, db) == "review"
    assert flag_for(False, None, gold, db) == "review"
    item = {"question_vi": "Ai đăng ký từ ngày 01/01/2023?", "slot_text": {"d": "ngày 01/01/2023"}}
    assert check_rephrase("Bao nhiêu người đăng ký từ 01/01/2023?", item)[1] is None


def test_retry_rejected_asks_again(tmp_path: Path) -> None:
    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 1)
    bad, _ = _fake("Ai sống ở miền Trung?")
    ledger = CostLedger(tmp_path / "l.jsonl")
    rephrase_file(inp, out, DeepSeekClient(_cfg(), ledger=ledger, transport=bad))
    good, _ = _fake("Ai đang sống ở Huế vậy?")
    stats = rephrase_file(inp, out, DeepSeekClient(_cfg(), ledger=ledger, transport=good),
                          retry_rejected=True)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert stats["accepted"] == 1 and len(rows) == 1
    assert rows[0]["rephrase_status"] == "accepted"


def test_roundtrip_rechecks_changed_questions(tmp_path: Path) -> None:
    import sqlite3

    from vitinsql.generate.roundtrip import roundtrip_file

    db_dir = tmp_path / "dbs" / "x"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "x.sqlite")
    con.execute("CREATE TABLE k (ho_ten TEXT, tp TEXT)")
    con.execute("INSERT INTO k VALUES ('An', 'Huế')")
    con.commit()
    con.close()
    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    _write_items(inp, 1)
    send, calls = _fake("```sql\nSELECT ho_ten FROM k WHERE tp = 'Huế'\n```")
    client = DeepSeekClient(_cfg(), ledger=CostLedger(tmp_path / "l.jsonl"), transport=send)
    roundtrip_file(inp, out, tmp_path / "dbs", client)
    roundtrip_file(inp, out, tmp_path / "dbs", client)  # unchanged: no new call
    assert len(calls) == 1
    row = json.loads(inp.read_text(encoding="utf-8"))
    row["question_vi"] = "Ai ở Huế?"
    inp.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    roundtrip_file(inp, out, tmp_path / "dbs", client)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(calls) == 2 and [r["question_vi"] for r in rows] == ["Ai ở Huế?"]
