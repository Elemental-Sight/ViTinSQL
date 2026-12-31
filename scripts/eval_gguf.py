"""Evaluate a GGUF file on this machine through llama.cpp's `llama-server` (greedy, non-thinking).

uv run python scripts/eval_gguf.py --server D:/llama/llama-server.exe --gguf model-Q8_0.gguf \
    --data data/processed/test_ood.jsonl --db-root data/custom_dbs --out report.json

Answers are saved one by one next to `--out` (`*.answers.jsonl`), so a stopped run continues.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from vitinsql.eval import load_processed_samples, run_eval
from vitinsql.eval.hf_predictor import dict_predictor, load_prompts
from vitinsql.prompts import extract_sql

SLOTS = 4  # questions answered at the same time
CONTEXT = 8192  # tokens per question, prompt and answer together


def call(url: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as res:
        return json.load(res)


def wait_ready(url: str, server: subprocess.Popen, seconds: int = 120) -> None:
    for _ in range(seconds):
        if server.poll() is not None:
            raise RuntimeError(f"llama-server stopped with code {server.returncode}")
        try:
            call(f"{url}/health")
            return
        except OSError:
            time.sleep(1)
    raise TimeoutError("llama-server is not ready")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("server", "gguf", "data", "db-root", "out"):
        ap.add_argument(f"--{name}", required=True, type=Path)
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    samples = load_processed_samples(args.data)[: args.limit]
    prompts = load_prompts(str(args.data))
    saved = args.out.with_suffix(".answers.jsonl")
    answers: dict[str, str] = {}
    if saved.exists():
        rows = map(json.loads, saved.read_text(encoding="utf-8").splitlines())
        answers = {r["id"]: r["text"] for r in rows}
    todo = [s.id for s in samples if s.id not in answers]
    url = f"http://127.0.0.1:{args.port}"

    if todo:
        cmd = [args.server, "-m", args.gguf, "--port", args.port, "-ngl", 99, "-np", SLOTS,
               "-c", SLOTS * CONTEXT, "--jinja", "--chat-template-kwargs",
               '{"enable_thinking": false}']
        with open(args.out.with_suffix(".server.log"), "w", encoding="utf-8") as log:
            server = subprocess.Popen([str(c) for c in cmd], stdout=log, stderr=log)
            try:
                wait_ready(url, server)

                def ask(sid: str) -> tuple[str, dict]:
                    body = {"messages": prompts[sid], "temperature": 0, "max_tokens": 256}
                    return sid, call(f"{url}/v1/chat/completions", body)

                start = time.time()
                with ThreadPoolExecutor(SLOTS) as pool, open(saved, "a", encoding="utf-8") as f:
                    for i, (sid, res) in enumerate(pool.map(ask, todo), 1):
                        answers[sid] = res["choices"][0]["message"]["content"] or ""
                        row = {"id": sid, "text": answers[sid]}
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                        f.flush()
                        if i % 50 == 0 or i == len(todo):
                            print(f"{i}/{len(todo)} {time.time() - start:.0f} s", flush=True)
            finally:
                server.terminate()
                server.wait()

    preds = {sid: extract_sql(text) for sid, text in answers.items()}
    report = run_eval(samples, dict_predictor(preds), args.db_root, model=args.gguf.stem)
    report.save_json(args.out)
    print(report.to_markdown())


if __name__ == "__main__":
    main()
