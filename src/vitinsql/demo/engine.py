"""Question + database -> SQL -> rows. The part shared by the demo page and any other client.

The model runs in llama.cpp's `llama-server`, a separate program that loads the GGUF file and
answers over HTTP on this machine only. Nothing here needs the internet.
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from vitinsql.db import execute_sql, load_schema, serialize_schema
from vitinsql.db.schema import quote_ident
from vitinsql.demo.chat import (
    CHAT_THRESHOLD,
    chat_messages,
    chat_probability,
    is_small_talk,
    route_messages,
)
from vitinsql.prompts import build_messages, extract_sql

CONTEXT = 8192  # tokens for one question: prompt and answer together
SQL_SLOT, CHAT_SLOT = 0, 1  # kept apart so that the schema stays in the cache of the SQL slot
MAX_ROWS = 200  # rows sent to the page
MAX_QUESTION_CHARS = 1000

Messages = list[dict[str, str]]


class Model(Protocol):
    name: str
    status: str  # loading | ready | failed

    def complete(self, messages: Messages, slot: int = SQL_SLOT) -> str: ...

    def first_token(self, messages: Messages) -> dict[str, float]:
        """Log-probability of the likeliest first tokens of the reply."""
        ...


_READ_QUERY = re.compile(r"\s*(select|with)\b", re.IGNORECASE)

ERRORS = {
    "model": "Model không trả lời được. Hãy tắt demo rồi mở lại.",
    "too_long": "Database này quá lớn so với model. Hãy thử database có ít bảng hơn.",
    "no_sql": "Model không viết được SQL cho câu này. Hãy thử hỏi theo cách khác.",
    "not_read": "SQL này không phải câu đọc dữ liệu nên không được chạy.",
    "no_such_table": "SQL dùng một bảng không có trong database. Hãy hỏi rõ hơn cần xem gì.",
    "no_such_column": "SQL dùng một cột không có trong database. Mở phần các bảng để xem tên cột.",
    "syntax_error": "SQL sai cú pháp nên không chạy được. Hãy thử hỏi theo cách khác.",
    "timeout": "SQL chạy quá 5 giây nên đã bị dừng. Hãy thu hẹp câu hỏi.",
}
OTHER_ERROR = "SQL không chạy được trên database này. Hãy thử hỏi theo cách khác."


class PromptTooLong(Exception):
    """The schema and question do not fit in the model's context."""


@dataclass(frozen=True)
class Answer:
    """What the page shows for one message. `error` is a `(type, message, detail)` or None.

    `text` is set only for small talk, which has no SQL.
    """

    text: str | None = None
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    truncated: bool = False
    seconds: float = 0.0
    error: tuple[str, str, str] | None = None

    def to_dict(self) -> dict[str, Any]:
        error = None
        if self.error:
            error = dict(zip(("type", "message", "detail"), self.error, strict=True))
        return {
            "text": self.text,
            "sql": self.sql,
            "columns": self.columns,
            "rows": self.rows,
            "truncated": self.truncated,
            "seconds": round(self.seconds, 2),
            "error": error,
        }


def find_databases(root: str | Path) -> dict[str, Path]:
    """`<id>/<id>.sqlite` (Spider's layout) and plain `<id>.sqlite` files under `root`."""
    root = Path(root)
    paths = [*root.glob("*.sqlite"), *root.glob("*/*.sqlite")]
    return {p.stem: p for p in sorted(paths, key=lambda p: p.stem)}


def _json_cell(value: Any) -> Any:
    return f"<{len(value)} byte>" if isinstance(value, bytes) else value


def preview_tables(db_path: Path, rows: int = 5) -> dict[str, dict[str, Any]]:
    """Row count (None if counting takes too long) and the first rows of every table."""
    found = {}
    for table in load_schema(db_path).tables:
        name = quote_ident(table.name)
        count = execute_sql(db_path, f"SELECT COUNT(*) FROM {name}")
        first = execute_sql(db_path, f"SELECT * FROM {name} LIMIT {int(rows)}")
        found[table.name] = {
            "count": count.rows[0][0] if count.ok else None,
            "columns": first.columns,
            "rows": [[_json_cell(v) for v in row] for row in first.rows],
        }
    return found


def answer_question(db_path: Path, question: str, model: Model) -> Answer:
    """Ask the model for SQL, then run it read-only. Failures come back inside the answer."""
    start = time.perf_counter()

    def failed(kind: str, sql: str | None = None, detail: str = "") -> Answer:
        message = ERRORS.get(kind, OTHER_ERROR)
        seconds = time.perf_counter() - start
        return Answer(sql=sql, seconds=seconds, error=(kind, message, detail))

    # Same prompt as in training and evaluation, so the measured accuracy applies here.
    messages = build_messages(serialize_schema(load_schema(db_path)), question)
    try:
        text = model.complete(messages)
    except PromptTooLong as exc:
        return failed("too_long", detail=str(exc))
    except (OSError, ValueError, KeyError) as exc:
        return failed("model", detail=str(exc))

    sql = extract_sql(text)
    if sql is None:
        return failed("no_sql", detail=text[:500])
    if not _READ_QUERY.match(sql):
        return failed("not_read", sql)
    res = execute_sql(db_path, sql, max_rows=MAX_ROWS)
    if not res.ok:
        return failed(res.error_type or "other", sql, res.error_message or "")
    return Answer(
        sql=sql,
        columns=res.columns,
        rows=[[_json_cell(v) for v in row] for row in res.rows],
        truncated=res.truncated,
        seconds=time.perf_counter() - start,
    )


def is_chat(tables: list[str], question: str, model: Model) -> bool:
    """True only if the message is clearly small talk; any doubt or failure means a question."""
    if is_small_talk(question):
        return True
    try:
        first = model.first_token(route_messages(tables, question))
    except (OSError, ValueError, KeyError, IndexError):
        return False
    return chat_probability(first) > CHAT_THRESHOLD


def respond(db_path: Path, message: str, model: Model, force_sql: bool = False) -> Answer:
    """Chat back to small talk, answer anything else with SQL (always, if `force_sql`)."""
    start = time.perf_counter()
    if not force_sql:
        tables = [t.name for t in load_schema(db_path).tables]
        if is_chat(tables, message, model):
            try:
                text = model.complete(chat_messages(tables, message), CHAT_SLOT).strip()
            except (OSError, ValueError, KeyError) as exc:
                return Answer(error=("model", ERRORS["model"], str(exc)))
            return Answer(text=text, seconds=time.perf_counter() - start)
    return answer_question(db_path, message, model)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LlamaServer:
    """Starts `llama-server` in the background and sends it chat requests."""

    def __init__(self, program: Path, gguf: Path, gpu_layers: int = 99) -> None:
        self.name = gguf.stem
        self.status = "loading"  # loading | ready | failed
        self.log_path = Path(tempfile.gettempdir()) / "vitinsql-llama-server.log"
        port = _free_port()
        self.url = f"http://127.0.0.1:{port}"
        cmd = [program, "-m", gguf, "--host", "127.0.0.1", "--port", port, "-ngl", gpu_layers,
               "-np", 2, "-c", 2 * CONTEXT, "--jinja", "--chat-template-kwargs",
               '{"enable_thinking": false}']
        with open(self.log_path, "w", encoding="utf-8") as log:
            self._process = subprocess.Popen([str(c) for c in cmd], stdout=log, stderr=log)
        threading.Thread(target=self._wait_ready, daemon=True).start()

    def _wait_ready(self, seconds: int = 180) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and self._process.poll() is None:
            try:
                urllib.request.urlopen(f"{self.url}/health", timeout=5).close()
                self.status = "ready"
                return
            except OSError:
                time.sleep(0.5)
        self.status = "failed"

    def complete(self, messages: Messages, slot: int = SQL_SLOT) -> str:
        """Greedy decoding, as in the evaluation."""
        return self._call(messages, slot, max_tokens=256)["message"]["content"] or ""

    def first_token(self, messages: Messages) -> dict[str, float]:
        choice = self._call(messages, CHAT_SLOT, max_tokens=1, logprobs=True, top_logprobs=10)
        likely = choice["logprobs"]["content"][0]["top_logprobs"]
        return {t["token"]: t["logprob"] for t in likely}

    def _call(self, messages: Messages, slot: int, **options: Any) -> dict[str, Any]:
        body = json.dumps(
            {"messages": messages, "temperature": 0, "id_slot": slot, **options}
        ).encode()
        req = urllib.request.Request(
            f"{self.url}/v1/chat/completions", body, {"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                return json.load(res)["choices"][0]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code == 400 and "context" in detail:
                raise PromptTooLong(detail) from exc
            raise

    def close(self) -> None:
        self._process.terminate()
        self._process.wait(timeout=20)
