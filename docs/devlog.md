# Devlog

## Phase 0: repo scaffolding
- Cloned empty repo `Elemental-Sight/ViTinSQL`; package/CLI name is `vitinsql`.
- Added `pyproject.toml` (Python >=3.11, uv, hatchling), ruff, pytest, CI, `.env.example`,
  `.gitignore`, Apache-2.0 `LICENSE`, README skeleton, `docs/licenses.md` (unverified items
  marked TODO), `configs/providers.yaml` (prices left empty on purpose).
- Added `.gitattributes` (`* text=auto eol=lf`) to remove LF/CRLF warnings on Windows.
- Verified (2026-12-13): `uv run ruff check .` passes; `uv run pytest` gives 2 passed;
  `uv run vitinsql --help` prints the command list.
- Pushed `main` and tag `v0.0.1` to `Elemental-Sight/ViTinSQL`.
- Data sources located for Phase 1 (public, no gating): `hoadm/vispider` and `hoadm/vibird`
  (both CC BY-SA 4.0). ViSpider train has 8,659 samples: `oss` 5,195, `gpt` 2,165,
  `human` 1,299 (per `translation_method`). The Spider SQLite databases are downloaded from the
  official Spider page into `data/spider/` (not committed).
- Local Spider check: train 7,000 + 1,659 (`train_others`) = 8,659, dev 1,034, test 2,147;
  every ViSpider `db_id` exists on disk; dev and train share no `db_id` (20 vs 140).
- Status: Phase 0 done. API cost: $0.

## Phase 1: DB layer and grader
- Merged PRs: #1 `db/` (`execute_sql` read-only with timeout and error types, `load_schema`,
  `serialize_schema`), #2 `eval/` (EX grader, error types, report, `vitinsql eval`),
  #3 `prompts/` (shared template, `extract_sql`), #4 `docs/sql_notes.md`.
- Only the fake model `gold` exists in `vitinsql eval`; real models come in later phases.
- The grader is slightly stricter than the official Spider script (duplicate rows and column
  order count). Extra error types beyond the spec: `other_error`, `gold_error`.
- Measured (2026-12-13, Windows):
  - `uv run ruff check .` clean; `uv run pytest`: 72 passed (includes the 20-sample quick eval
    that runs in CI).
  - Gold-vs-gold on Spider dev: EX 100.0% (1034/1034), about 5 s.
    `uv run vitinsql eval --model gold --samples data/spider/spider_data/dev.json --db-root data/spider/spider_data/database`
  - Gold-vs-gold on ViSpider dev (`--exclude-method gpt`): EX 100.0% (1034/1034), all 10 SQL
    classes at 100%. All 1,034 dev samples have `translation_method = oss`, so dev has no
    `human` samples. Same command with `--samples data/vispider/vispider_dev.json`.
  - ViSpider dev and Spider dev align one to one: same `db_id` and same gold SQL for 1,034/1,034.
  - Ad hoc scripts (not in the repo): `load_schema` + `serialize_schema` on all 166 databases in
    `database/` ran with 0 failures; schema text is 556 chars at minimum, 1,656 median, 17,989
    at maximum. Grader sanity on Spider dev: `SELECT 1` scores 1.1%, no SQL scores 0.0%, gold
    without its `WHERE` scores 56.2%. `format_answer` then `extract_sql` then grader: 100.0%.
- Status: Phase 1 done. API cost: $0. Next: Phase 2 (dataset: clean, splits, leakage test).
