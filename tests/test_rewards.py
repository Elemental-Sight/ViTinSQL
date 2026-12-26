"""The GRPO reward and the question filter that keeps lucky answers out."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from vitinsql.data.rl import build_rl, is_guessable
from vitinsql.eval.grader import ErrorType, GradeResult
from vitinsql.rewards import make_sql_reward, reward_from_grade
from vitinsql.train.config import GrpoConfig, load_grpo_config, load_sft_config
from vitinsql.train.data import read_jsonl

REPO = Path(__file__).resolve().parents[1]
GOLD = "SELECT ten FROM mon WHERE gia > 10"


@pytest.fixture
def db_root(tmp_path: Path) -> Path:
    folder = tmp_path / "database" / "quan"
    folder.mkdir(parents=True)
    conn = sqlite3.connect(folder / "quan.sqlite")
    conn.executescript("CREATE TABLE mon (ten TEXT, gia INT);"
                       "INSERT INTO mon VALUES ('pho', 40), ('tra', 5);")
    conn.close()
    return tmp_path / "database"


def test_reward_ranks_right_over_running_over_broken(db_root: Path) -> None:
    answers = [
        "```sql\nSELECT ten FROM mon WHERE gia >= 40\n```",  # right
        "```sql\nSELECT ten FROM mon\n```",  # runs, other result
        "```sql\nSELECT ten FROM mon WHERE gia > 99\n```",  # runs, empty
        "```sql\nSELECT gia_ban FROM mon\n```",  # unknown column
        "Tôi không biết",  # no SQL
    ]
    reward = make_sql_reward(db_root)
    n = len(answers)
    # TRL also passes prompts, completion_ids, trainer_state and the other columns
    scores = reward(prompts=["p"] * n, completions=answers, completion_ids=[[1]] * n,
                    db_id=["quan"] * n, gold_sql=[GOLD] * n, id=["x"] * n, trainer_state=None)
    assert scores == [1.0, 0.1, 0.1, 0.0, 0.0]


def test_answer_cannot_change_the_database(db_root: Path) -> None:
    reward = make_sql_reward(db_root)
    assert reward(["```sql\nDELETE FROM mon\n```"], ["quan"], [GOLD]) == [0.0]
    assert reward([f"```sql\n{GOLD}\n```"], ["quan"], [GOLD]) == [1.0]


def test_failed_gold_gives_no_reward() -> None:
    assert reward_from_grade(GradeResult(False, ErrorType.GOLD_ERROR)) is None


@pytest.mark.parametrize(("rows", "expected"), [
    ([], True), ([(0,)], True), ([(None,)], True), ([(0, None)], True),
    ([(3,)], False), ([("a", 0)], False), ([("",)], False),
])
def test_is_guessable(rows: list[tuple], expected: bool) -> None:
    assert is_guessable(rows) is expected


def test_build_rl_filters_and_drops_answers(db_root: Path, tmp_path: Path) -> None:
    def row(i: int, question: str, sql: str) -> dict:
        return {"id": str(i), "db_id": "quan", "sql_class": "SIMPLE", "question_vi": question,
                "gold_sql": sql, "messages": [{"role": "user", "content": question},
                                              {"role": "assistant", "content": sql}]}

    train, out = tmp_path / "train.jsonl", tmp_path / "train_rl.jsonl"
    rows = [row(1, "a", GOLD), row(2, "a", GOLD), row(3, "b", "SELECT COUNT(*) FROM mon LIMIT 0"),
            row(4, "c", "SELECT COUNT(*) FROM mon WHERE gia > 99"), row(5, "d", "SELECT x FROM y")]
    train.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    stats = build_rl(train, db_root, out)
    assert stats == {"total": 5, "kept": 1, "guessable": 2, "gold_error": 1, "big_db": 0,
                     "duplicate": 1}
    kept = read_jsonl(out)
    assert [r["id"] for r in kept] == ["1"]
    assert [m["role"] for m in kept[0]["messages"]] == ["user"]


def test_build_rl_refuses_eval_files(tmp_path: Path) -> None:
    for name in ("dev_in_domain.jsonl", "test_ood.jsonl"):
        with pytest.raises(ValueError, match="eval data"):
            build_rl(tmp_path / name, tmp_path, tmp_path / "out.jsonl")


def test_grpo_config() -> None:
    cfg = load_grpo_config(REPO / "configs" / "grpo.yaml")
    assert load_sft_config(REPO / "configs" / cfg.sft_config).output_dir.name.endswith("sft-v2.1")
    with pytest.raises(ValidationError):
        GrpoConfig(num_generations=1)
