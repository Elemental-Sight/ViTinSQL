"""Tests for the prompt template and `extract_sql` (pure string handling, no model needed)."""

from __future__ import annotations

import pytest

from vitinsql.prompts import (
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_REASONING,
    build_messages,
    build_user_prompt,
    extract_sql,
    format_answer,
)

SCHEMA = 'CREATE TABLE "employee" (\n  "id" INTEGER,\n  "name" TEXT\n);'
QUESTION = "Có bao nhiêu nhân viên?"


# --- template ----------------------------------------------------------------------------------


def test_schema_comes_before_question_and_hint() -> None:
    text = build_user_prompt(SCHEMA, QUESTION, evidence="nhân viên nằm trong bảng employee")
    assert text.index(SCHEMA) < text.index(QUESTION) < text.index("nhân viên nằm trong")


def test_hint_section_only_when_evidence_given() -> None:
    assert "### Hint" not in build_user_prompt(SCHEMA, QUESTION)
    assert "### Hint" not in build_user_prompt(SCHEMA, QUESTION, evidence="   ")


def test_prompt_prefix_is_stable_across_questions_on_the_same_database() -> None:
    """Cache-friendliness: two questions share an identical prefix up to the question."""
    a = build_user_prompt(SCHEMA, "Câu hỏi một?")
    b = build_user_prompt(SCHEMA, "Câu hỏi hai?")
    prefix = a[: a.index("### Question")]
    assert b.startswith(prefix)
    assert build_user_prompt(SCHEMA, QUESTION) == build_user_prompt(SCHEMA, QUESTION)


def test_build_messages_for_inference() -> None:
    msgs = build_messages(SCHEMA, QUESTION)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == SYSTEM_PROMPT


def test_build_messages_for_training_includes_answer() -> None:
    msgs = build_messages(SCHEMA, QUESTION, answer_sql="SELECT COUNT(*) FROM employee")
    assert [m["role"] for m in msgs] == ["system", "user", "assistant"]
    assert msgs[2]["content"] == "```sql\nSELECT COUNT(*) FROM employee\n```"


def test_reasoning_variant() -> None:
    msgs = build_messages(
        SCHEMA,
        QUESTION,
        with_reasoning=True,
        answer_sql="SELECT COUNT(*) FROM employee",
        reasoning="Đếm số dòng của bảng employee.",
    )
    assert msgs[0]["content"] == SYSTEM_PROMPT_REASONING
    assert msgs[2]["content"].startswith("<think>\nĐếm số dòng")
    assert extract_sql(msgs[2]["content"]) == "SELECT COUNT(*) FROM employee"


def test_reasoning_ignored_when_variant_is_off() -> None:
    msgs = build_messages(SCHEMA, QUESTION, answer_sql="SELECT 1", reasoning="bỏ qua")
    assert "<think>" not in msgs[2]["content"]


# --- extract_sql -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("```sql\nSELECT 1\n```", "SELECT 1"),
        ("```SQL\nSELECT 1\n```", "SELECT 1"),
        ("```\nSELECT 1\n```", "SELECT 1"),
        ("Đây là SQL:\n```sql\nSELECT name FROM t\n```\nHy vọng giúp ích.", "SELECT name FROM t"),
        ("```sql\nSELECT 1;\n```", "SELECT 1"),
        ("```sql\nSELECT a\nFROM t\nWHERE b = 1\n```", "SELECT a\nFROM t\nWHERE b = 1"),
        ("```sql\nSELECT 1\n```\nHoặc:\n```sql\nSELECT 2\n```", "SELECT 2"),  # last block wins
        ("```python\nprint(1)\n```\n```sql\nSELECT 1\n```", "SELECT 1"),
        ("```sql\nSELECT name FROM t WHERE x = 1", "SELECT name FROM t WHERE x = 1"),  # cut off
        ("SELECT COUNT(*) FROM employee", "SELECT COUNT(*) FROM employee"),
        ("Kết quả:\nselect 1 from t;\n\nGiải thích: ...", "select 1 from t"),
        ("WITH a AS (SELECT 1) SELECT * FROM a", "WITH a AS (SELECT 1) SELECT * FROM a"),
    ],
)
def test_extract_sql_formats(text: str, expected: str) -> None:
    assert extract_sql(text) == expected


@pytest.mark.parametrize(
    "text", [None, "", "   ", "Xin lỗi, tôi không biết.", "```python\nx = 1\n```"]
)
def test_extract_sql_returns_none_when_no_sql(text: str | None) -> None:
    assert extract_sql(text) is None


def test_think_block_is_removed() -> None:
    thinking = "<think>\nCó thể dùng ```sql\nSELECT 0\n``` nhưng không.\n</think>\n"
    assert extract_sql(thinking + "```sql\nSELECT 1\n```") == "SELECT 1"


def test_closing_think_tag_without_opening_tag() -> None:
    assert extract_sql("lý do ở đây\n</think>\n```sql\nSELECT 1\n```") == "SELECT 1"


def test_unfinished_think_block_gives_none() -> None:
    assert extract_sql("<think>\nđang nghĩ ```sql\nSELECT 1\n```") is None


def test_format_answer_roundtrip() -> None:
    sql = (
        "SELECT d.name, COUNT(*)\n"
        "FROM employee e JOIN department d ON e.dept_id = d.id\n"
        "GROUP BY d.name"
    )
    assert extract_sql(format_answer(sql)) == sql
    assert extract_sql(format_answer(sql, reasoning="join hai bảng")) == sql
