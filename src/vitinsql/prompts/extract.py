"""Pull the SQL out of a model's reply, tolerating the many ways models format it."""

from __future__ import annotations

import re

_THINK_CLOSED = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
# ```lang\n body ```  (the closing fence may be missing when generation was cut off)
_FENCE = re.compile(r"```([A-Za-z0-9_+-]*)[ \t]*\r?\n(.*?)(?:```|\Z)", re.DOTALL)
_ACCEPTED_LANGS = {"", "sql", "sqlite", "sqlite3"}
_SQL_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE | re.MULTILINE)


def _strip_thinking(text: str) -> str | None:
    """Drop `<think>` reasoning. Returns None if the reasoning never finished."""
    text = _THINK_CLOSED.sub("", text)
    # Some chat templates pre-fill the opening tag, so the reply only has `...</think>`.
    if "</think>" in text.lower() and "<think>" not in text.lower():
        text = re.split(r"</think>", text, flags=re.IGNORECASE)[-1]
    if "<think>" in text.lower():
        return None  # thinking was cut off: any SQL inside it is not a real answer
    return text


def _clean(sql: str) -> str | None:
    sql = sql.strip().strip("`").strip().rstrip(";").strip()
    return sql or None


def extract_sql(text: str | None) -> str | None:
    """Return the SQL query in `text`, or None if there is none.

    Order of preference:
    1. the LAST fenced code block tagged `sql` (or untagged); blocks in other languages are ignored;
    2. otherwise the first plain `SELECT ...` / `WITH ...` statement, up to the first blank line.
    Reasoning inside `<think>...</think>` is removed first. A trailing `;` is dropped.
    """
    if not text:
        return None
    body = _strip_thinking(text)
    if body is None:
        return None

    blocks = [
        code
        for lang, code in _FENCE.findall(body)
        if lang.lower() in _ACCEPTED_LANGS and code.strip()
    ]
    if blocks:
        return _clean(blocks[-1])

    match = _SQL_START.search(body)
    if match:
        snippet = re.split(r"\n\s*\n", body[match.start():].strip(), maxsplit=1)[0]
        return _clean(snippet)
    return None
