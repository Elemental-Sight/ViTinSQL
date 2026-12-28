"""The demo's local web server (standard library only).

GET  /            the chat page
GET  /api/state   model status and the databases with their tables
GET  /api/tables?db=ban_hang   row count and first rows of each table
POST /api/ask     {"db": "ban_hang", "question": "..."} -> SQL and rows, or a text reply
                  ("force_sql": true skips the small-talk check)

It listens on 127.0.0.1, so other machines cannot reach it. A web page open in the same browser
could still try, so requests with a foreign Host header or a non-JSON body are refused.
"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from vitinsql.db import load_schema
from vitinsql.demo.engine import MAX_QUESTION_CHARS, Model, find_databases, preview_tables, respond
from vitinsql.demo.samples import display_name, example_questions

_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
_CSP = "default-src 'self'; frame-ancestors 'none'"
_MAX_BODY = 64 * 1024


class _Server(ThreadingHTTPServer):
    # On Windows, reusing an address would let two demos listen on the same port.
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def describe_database(db_id: str, path: Path) -> dict[str, Any]:
    schema = load_schema(path)
    tables = []
    for t in schema.tables:
        links = {fk.column: fk for fk in t.foreign_keys}
        columns = [
            {
                "name": c.name,
                "type": c.type,
                "key": c.pk_position > 0,
                "ref": links[c.name].ref_table if c.name in links else None,
                "ref_column": links[c.name].ref_column if c.name in links else None,
            }
            for c in t.columns
        ]
        tables.append({"name": t.name, "columns": columns})
    return {
        "id": db_id,
        "name": display_name(db_id),
        "tables": tables,
        "examples": example_questions(db_id, schema),
    }


def _static_files() -> dict[str, tuple[bytes, str]]:
    """Every page file by URL. Only these can be served, so a URL cannot reach other files."""
    root = files("vitinsql.demo") / "static"
    found = {}
    for folder, prefix in ((root, "/"), (root / "fonts", "/fonts/")):
        for item in folder.iterdir():
            kind = _TYPES.get(Path(item.name).suffix)
            if kind:
                found[prefix + item.name] = (item.read_bytes(), kind)
    found["/"] = found["/index.html"]
    return found


def make_server(model: Model, db_root: str | Path, port: int = 7860) -> ThreadingHTTPServer:
    """Build the server; call `serve_forever()` on the result. `port=0` picks a free port."""
    databases = find_databases(db_root)
    if not databases:
        raise FileNotFoundError(f"no .sqlite file in {db_root}")
    described = [describe_database(k, p) for k, p in databases.items()]
    static = _static_files()
    one_at_a_time = threading.Lock()  # the model answers one question at a time

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", _CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, data: Any) -> None:
            body = json.dumps(data, ensure_ascii=False).encode()
            self._send(code, body, "application/json; charset=utf-8")

        def _local(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host in ("127.0.0.1", "localhost"):
                return True
            self.close_connection = True
            self._json(403, {"message": "Chỉ dùng được trên máy này."})
            return False

        def do_GET(self) -> None:  # noqa: N802 - name set by the base class
            if not self._local():
                return
            url = urlsplit(self.path)
            path = url.path
            if path == "/api/state":
                state = {"name": model.name, "status": model.status}
                self._json(200, {"model": state, "databases": described})
            elif path == "/api/tables":
                db_path = databases.get(parse_qs(url.query).get("db", [""])[0])
                if db_path is None:
                    return self._json(404, {"message": "Không có database này."})
                self._json(200, preview_tables(db_path))
            elif path in static:
                self._send(200, *static[path])
            else:
                self._json(404, {"message": "Không có trang này."})

        def do_POST(self) -> None:  # noqa: N802
            if not self._local():
                return
            self.close_connection = True
            if self.path != "/api/ask":
                return self._json(404, {"message": "Không có trang này."})
            if self.headers.get_content_type() != "application/json":
                return self._json(415, {"message": "Cần gửi dữ liệu JSON."})
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= _MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(size))
                db_path, question = databases[body["db"]], body["question"].strip()
            except (ValueError, KeyError, TypeError, AttributeError):
                return self._json(400, {"message": "Yêu cầu không hợp lệ."})
            if not question or len(question) > MAX_QUESTION_CHARS:
                message = f"Câu hỏi cần có từ 1 đến {MAX_QUESTION_CHARS} ký tự."
                return self._json(400, {"message": message})
            if model.status != "ready":
                return self._json(503, {"message": "Model chưa sẵn sàng."})
            with one_at_a_time:
                answer = respond(db_path, question, model, body.get("force_sql") is True)
            self._json(200, answer.to_dict())

        def log_message(self, *args: Any) -> None:
            """Keep the terminal quiet."""

    return _Server(("127.0.0.1", port), Handler)
