"""The demo's engine and web server, with a fake model (no GPU, no llama-server)."""

import json
import math
import sqlite3
import threading
import urllib.error
import urllib.request

import pytest

from vitinsql.custom_dbs import BUILDERS
from vitinsql.demo.engine import (
    MAX_ROWS,
    PromptTooLong,
    answer_question,
    find_databases,
    respond,
)
from vitinsql.demo.samples import NAMES, QUESTIONS
from vitinsql.demo.server import make_server


@pytest.fixture
def db_root(tmp_path):
    (tmp_path / "shop").mkdir()
    with sqlite3.connect(tmp_path / "shop" / "shop.sqlite") as conn:
        conn.execute("CREATE TABLE khach (ma INTEGER PRIMARY KEY, ten TEXT, anh BLOB)")
        conn.executemany("INSERT INTO khach VALUES (?, ?, ?)",
                         [(i, f"Khách {i}", b"xy") for i in range(MAX_ROWS + 5)])
    conn.close()
    return tmp_path


class FakeModel:
    """Answers every SQL prompt with `text`; `chat` is how sure it is that a message is chat."""

    name = "fake"
    status = "ready"

    def __init__(self, text="SELECT COUNT(*) FROM khach", chat=0.0):
        self.text, self.chat, self.seen = text, chat, []

    def complete(self, messages, slot=0):
        self.seen.append(messages)
        if isinstance(self.text, Exception):
            raise self.text
        return "Chào bạn!" if slot == 1 else self.text

    def first_token(self, messages):
        return {"A": math.log(1 - self.chat or 1e-9), "B": math.log(self.chat or 1e-9)}


def test_answer_runs_the_sql(db_root) -> None:
    model = FakeModel("```sql\nSELECT ten, anh FROM khach WHERE ma = 1\n```")
    ans = answer_question(find_databases(db_root)["shop"], "Khách số 1 là ai?", model)
    assert ans.error is None
    assert ans.columns == ["ten", "anh"]
    assert ans.rows == [["Khách 1", "<2 byte>"]]
    prompt = model.seen[0][-1]["content"]
    assert "CREATE TABLE" in prompt and "Khách số 1 là ai?" in prompt


def test_long_results_are_cut(db_root) -> None:
    ans = answer_question(db_root / "shop/shop.sqlite", "?", FakeModel("SELECT * FROM khach"))
    assert len(ans.rows) == MAX_ROWS and ans.truncated


@pytest.mark.parametrize(("text", "kind"), [
    ("Tôi không biết", "no_sql"),
    ("```sql\nDROP TABLE khach\n```", "not_read"),
    ("```sql\nATTACH 'x.db' AS x\n```", "not_read"),
    ("```sql\nWITH a AS (SELECT 1) DELETE FROM khach\n```", "readonly_violation"),
    ("SELECT gia FROM khach", "no_such_column"),
    ("SELECT * FROM hang", "no_such_table"),
])
def test_bad_sql_gives_a_message(db_root, text, kind) -> None:
    ans = answer_question(db_root / "shop/shop.sqlite", "?", FakeModel(text)).to_dict()
    assert ans["error"]["type"] == kind and ans["error"]["message"]
    assert ans["rows"] == []


@pytest.mark.parametrize(("exc", "kind"), [(OSError("x"), "model"), (PromptTooLong(), "too_long")])
def test_model_failure_gives_a_message(db_root, exc, kind) -> None:
    assert answer_question(db_root / "shop/shop.sqlite", "?", FakeModel(exc)).error[0] == kind


def test_small_talk_gets_a_text_reply(db_root) -> None:
    db = db_root / "shop/shop.sqlite"
    assert respond(db, "Xin chào", FakeModel(chat=0.9)).text == "Chào bạn!"
    assert respond(db, "OK!", FakeModel(chat=0.0)).text == "Chào bạn!"
    # In doubt, or when the user insists, it is a data question.
    assert respond(db, "Còn hàng không?", FakeModel(chat=0.6)).sql
    assert respond(db, "Xin chào", FakeModel(chat=0.9), force_sql=True).sql


def test_failed_check_means_a_data_question(db_root) -> None:
    model = FakeModel()
    model.first_token = lambda messages: {}["x"]
    assert respond(db_root / "shop/shop.sqlite", "Có bao nhiêu khách?", model).sql


def test_samples_match_the_custom_databases() -> None:
    assert set(NAMES) == set(QUESTIONS) == set(BUILDERS)


@pytest.fixture
def url(db_root):
    server = make_server(FakeModel(), db_root, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def fetch(url, body=None, **headers):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json"} | {
        k.replace("_", "-"): v for k, v in headers.items()
    }
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers)) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def test_server_page_state_and_question(url) -> None:
    for path in ("/", "/app.js", "/style.css", "/fonts/be-vietnam-pro-latin-400.woff2"):
        assert fetch(url + path)[0] == 200
    state = json.loads(fetch(url + "/api/state")[1])
    assert state["databases"][0]["tables"][0]["name"] == "khach"
    tables = json.loads(fetch(url + "/api/tables?db=shop")[1])
    assert tables["khach"]["count"] == MAX_ROWS + 5
    assert tables["khach"]["rows"][0] == [0, "Khách 0", "<2 byte>"]
    assert fetch(url + "/api/tables?db=../x")[0] == 404
    code, body = fetch(url + "/api/ask", {"db": "shop", "question": "Có bao nhiêu khách?"})
    assert code == 200 and json.loads(body)["rows"] == [[MAX_ROWS + 5]]


def test_server_refuses_bad_requests(url) -> None:
    good = {"db": "shop", "question": "a"}
    assert fetch(url + "/../server.py")[0] == 404
    assert fetch(url + "/api/ask", {"db": "../x", "question": "a"})[0] == 400
    assert fetch(url + "/api/ask", {"db": "shop", "question": "  "})[0] == 400
    assert fetch(url + "/api/ask", [1])[0] == 400
    assert fetch(url + "/api/ask", good, Content_Type="text/plain")[0] == 415
    assert fetch(url + "/api/state", Host="evil.example")[0] == 403
