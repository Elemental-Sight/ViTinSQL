"""Prompt template and SQL extraction shared by teacher, training, eval and demo."""

from vitinsql.prompts.extract import extract_sql
from vitinsql.prompts.template import (
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_REASONING,
    build_messages,
    build_user_prompt,
    format_answer,
)

__all__ = [
    "SYSTEM_PROMPT",
    "SYSTEM_PROMPT_REASONING",
    "build_messages",
    "build_user_prompt",
    "extract_sql",
    "format_answer",
]
