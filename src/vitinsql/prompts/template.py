"""The one prompt template shared by the teacher, training, evaluation and the demo.

Layout of the user message (the order matters for cost):

1. the database schema FIRST,
2. then the Vietnamese question,
3. then optional background knowledge (BIRD's `evidence`).

LLM providers cache a repeated prompt *prefix*. The system prompt and the schema never change
for questions on the same database, so putting them first makes every later question on that
database cheaper (see the DeepSeek cache rules in AGENTS.md).
"""

from __future__ import annotations

SYSTEM_PROMPT = (
    "You are an expert in SQLite. Given a database schema and a question in Vietnamese, "
    "write one SQLite query that answers the question. "
    "Reply with only the SQL inside a single ```sql code block."
)

SYSTEM_PROMPT_REASONING = (
    "You are an expert in SQLite. Given a database schema and a question in Vietnamese, "
    "write one SQLite query that answers the question. "
    "First think briefly inside <think>...</think> tags, then give only the final SQL "
    "inside a single ```sql code block."
)


def build_user_prompt(schema_text: str, question: str, evidence: str | None = None) -> str:
    """Schema first, then the question, then the optional hint."""
    parts = [
        "### Database schema",
        schema_text.strip(),
        "",
        "### Question",
        question.strip(),
    ]
    if evidence and evidence.strip():
        parts.extend(["", "### Hint", evidence.strip()])
    return "\n".join(parts)


def format_answer(sql: str, reasoning: str | None = None) -> str:
    """The assistant reply used as a training target (and the format the model must produce)."""
    block = f"```sql\n{sql.strip()}\n```"
    if reasoning is None:
        return block
    return f"<think>\n{reasoning.strip()}\n</think>\n{block}"


def build_messages(
    schema_text: str,
    question: str,
    evidence: str | None = None,
    with_reasoning: bool = False,
    answer_sql: str | None = None,
    reasoning: str | None = None,
) -> list[dict[str, str]]:
    """Chat messages for inference, or for training when `answer_sql` is given.

    `with_reasoning` switches to the variant that asks for a short `<think>` block first.
    `reasoning` is only used together with `answer_sql` (the teacher's thinking text).
    """
    system = SYSTEM_PROMPT_REASONING if with_reasoning else SYSTEM_PROMPT
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": build_user_prompt(schema_text, question, evidence)},
    ]
    if answer_sql is not None:
        think = reasoning if with_reasoning else None
        messages.append({"role": "assistant", "content": format_answer(answer_sql, think)})
    return messages
