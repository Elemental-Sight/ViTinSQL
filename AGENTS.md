# ViTinSQL: project rules for coding agents

Goal: a ~2B model (default `Qwen/Qwen3.5-2B`, verify name on Hugging Face) that turns Vietnamese
questions into SQLite SQL, via SFT, then DeepSeek distillation, then GRPO. Runs offline on a
6GB laptop GPU; training runs on Colab/Kaggle T4 16GB.

## How to work
- Work phase by phase. After each phase: run tests, update `docs/devlog.md`, commit, then STOP
  and report (what was done, how to run, measured results, API cost) and wait for confirmation.
- Read `docs/decisions.md` at the start of a session; add a line there (with the reason) whenever
  the owner settles a choice.
- Ask when something is ambiguous or a major choice is needed. The owner is new to SQL/DB:
  explain SQL and design decisions briefly in docstrings or `docs/`.
- Never invent numbers. Every number comes from a real run, with the command to reproduce it.
- Conventional Commits; one branch per feature; merge via PR.
- Provider model names, prices and limits change: read them from `configs/providers.yaml` and
  verify against official docs. Report discrepancies.

## Hard rules
- Teacher: DeepSeek API only (optional Groq free tier, one account). No GPT/Claude/Gemini as
  teacher or training-data source. OpenAI may only check eval questions (never training data).
  No multi-account tricks, no rate-limit evasion.
- Paid APIs have a hard budget per provider, set by the owner in `configs/budget.local.yaml`
  (local only, never committed; no file = no paid call). Track real cost from `usage` in
  `data/cost_ledger.jsonl` (local). Always run `--limit 100` first, report cost to the owner,
  wait for approval before a full run. Do not write budget or spend amounts in committed files.
- Do not use ViText2SQL. Do not use eval data (incl. custom DBs / `test_ood`) for training,
  including RL. No `db_id` may appear in both train and eval (automated test).
- Never commit API keys (`.env` only), large data or checkpoints.
- Derived data is CC BY-SA 4.0 with attribution; record `translation_method` per sample.
- Code must run on Windows and Linux; note anything Linux-only.

## Phases
0. Repo scaffolding (CI green, `vitinsql --help`).
1. DB layer (`db/`) + grader (`eval/`); gold SQL of dev set scores EX about 100%; `docs/sql_notes.md`.
2. Dataset from existing data: clean, splits, leakage test, stats.
3. Baseline + SFT (QLoRA, Unsloth + TRL).
4. Custom DBs (5 databases) + `test_ood` (owner reviews questions).
5. DeepSeek distillation: SFT v2 trained from the base model on train questions whose SQL is
   written by DeepSeek and kept only if its result matches the gold result (else gold SQL).
   Same config as SFT v1, so the comparison shows what the teacher adds.
6. GRPO with execution rewards, starting from the best SFT model (v1 or v2).
7. Export GGUF Q4_K_M, speed benchmark, offline demo (`vitinsql demo`, a local chat page).
8. Polish and release v1.0.0.

## Engineering standards
Python >=3.11, uv, type hints, docstrings, ruff clean, pytest (no GPU or API key needed in CI),
fixed seeds, configs in `configs/` (YAML + pydantic).
