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
- Status: Phase 0 done.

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
- Status: Phase 1 done. Next: Phase 2 (dataset: clean, splits, leakage test).

## Phase 2: dataset from existing data
- Added `data/` (`clean`, `normalize`, `leakage`, `build`, `config`), `configs/data.yaml`, the
  command `vitinsql data build`, `tests/test_data.py` and `docs/data.md` (full statistics).
- Decisions: ViBIRD left out for now (optional, needs the large BIRD databases); `dev_in_domain`
  also drops empty-gold samples so EX is not inflated (`drop_empty_dev` in the config).
- Why empty gold is dropped: running ViSpider train gold SQL on Spider gave 7,040 rows-returning,
  1,616 empty, 3 failing. The empty ones sit in databases with empty tables (`geo`, `scholar`,
  `academic`, `restaurants`, `imdb`, `yelp`), so execution cannot tell right from wrong there.
- Measured (2026-12-13): `uv run vitinsql data build` (about 23 s).
  - train: 8,659 loaded, 5,071 kept (`human` 1,251, `oss` 3,820), 146 databases. Dropped:
    `gpt` 2,165, empty result 1,422, gold error 1.
  - dev_in_domain: 1,034 loaded, 985 kept (all `oss`), 20 databases. Dropped: empty result 49.
  - No `db_id` in both train and eval; the check runs in the build and in `tests/test_data.py`.
  - SQL rewrite with sqlglot: 4,471 rewritten, 600 unchanged, 0 rejected.
  - Longest train prompt: 18,753 characters (`baseball_1`); median 2,429. Token counts need the
    Qwen tokenizer (Phase 3), so `max_seq_length` is still to be chosen.
  - `uv run ruff check .` clean; `uv run pytest`: 83 passed.
- Status: Phase 2 done. Next: Phase 3 (baseline and SFT).

## Phase 3: baseline and SFT (code ready, GPU runs pending)
- Added `train/` (`config`, `data`, `loader`), `eval/hf_predictor.py`, `configs/sft.yaml`,
  `scripts/pack_kaggle_data.py`, `notebooks/01_baseline.ipynb` and `notebooks/02_sft.ipynb`.
- Base model: `Qwen/Qwen3.5-2B` (Apache-2.0, multimodal checkpoint, we use text only). Training
  follows Unsloth's Qwen3.5 recipe: 16-bit LoRA (`load_in_4bit: false`), fp16 on T4, pinned
  `trl==0.22.2`, `transformers==5.2.0`. Decoding for eval is greedy, non-thinking.
- `max_seq_length` 3072. Samples that are longer are dropped, not truncated. Measured with the
  Qwen3.5 tokenizer on `train.jsonl`: 5,071 -> 4,819 kept (252 dropped) at 3072; 4,315 kept
  (756 dropped) at 2048. All 985 dev prompts fit (longest 2,185 tokens).
- Checked on the real chat template: the training text is exactly the inference prompt plus the
  answer, so SFT and eval see the same prompt. Loss is masked to the SQL answer only (the part
  after the empty `<think></think>` block); the notebook asserts this before training.
- Data for Kaggle: `uv run python scripts/pack_kaggle_data.py` writes `dist/vitinsql-data.zip`
  (train, dev, and the 20 dev databases; 32.7 MB). Upload it as a private Kaggle dataset.
- Tests (2026-12-13): `uv run ruff check .` clean; `uv run pytest`: 102 passed. The notebooks are only syntax- and import-checked here
  (`tests/test_notebooks.py`); the GPU code path is **not run yet**.
- Unknowns until the first Kaggle run: whether `FastLanguageModel` loads Qwen3.5-2B (the loader
  falls back to `FastVisionModel`), whether the default LoRA target modules cover the hybrid
  linear-attention layers, and peak memory at 3072 tokens.
- Baseline (Kaggle T4, 2026-12-19, full dev_in_domain, greedy): EX 464/985 = 47.1%. Weakest
  classes SET_OP 18.3% and JOIN_ORDER 25.8%; 125 of 521 failures are `no_such_column`. Report:
  `docs/results/baseline-qwen3.5-2b.{json,md}`. `FastLanguageModel` loads Qwen3.5-2B (no vision
  fallback needed); Unsloth falls back to float32 on T4, so SFT memory/time is still unmeasured.
- SFT v1 (Kaggle T4, 2026-12-20, full dev_in_domain, greedy): EX 671/985 = 68.1% (baseline 47.1%,
  +21.0 points). Biggest gains: ORDER_LIMIT +36.8, SET_OP +33.8, JOIN_ORDER +29.0, GROUP_BY +27.4;
  weakest now NESTED 50.6%, SET_OP 52.1%. `no_such_table` 19 -> 1. `pets_1` went down (48% -> 38%).
  Report: `docs/results/sft-v1.{json,md}`. 604 steps, train_runtime 13,962.5 s, mean train_loss 0.110
  (0.548 at step 10, 0.054 at step 600), peak GPU memory 9.9 GB; whole notebook ran 14,943.5 s. LoRA (r=16) covers q/k/v/o and
  MLP only; the linear-attention projections (`in_proj_qkv`, `in_proj_z`, `out_proj`) are not adapted
  (possible v2 experiment). Single run, no repeat with another seed.
- Status: in progress.

## Phase 4 (part 1): custom databases
- Added `custom_dbs/` (`ban_hang`, `quan_an`, `nhan_su`, shared `vn` helpers) and the command
  `vitinsql data custom-dbs`, which writes `data/custom_dbs/<db_id>/<db_id>.sqlite` (Spider's
  layout, git-ignored). Data is generated with a fixed seed from fixed name and place lists, so
  the same seed gives the same rows on any machine (checked by tests, no dependency on Faker).
- Identifiers are Vietnamese without diacritics (`khach_hang`, `ngay_dat`): harder for a model
  trained on English Spider schemas, which is the point of an out-of-domain set.
- Built in on purpose: no empty table (Spider's empty tables made EX meaningless there), some
  rows with no match on the other side (customers with no orders, dishes never sold, employees
  who never took leave) and one NULL foreign key (`nhan_vien.ma_quan_ly` of the director).
- Measured (2026-12-17): `uv run vitinsql data custom-dbs`.
  - `ban_hang`: khach_hang 60, danh_muc 5, san_pham 23, don_hang 180, chi_tiet_don_hang 451.
  - `quan_an`: chi_nhanh 4, mon_an 20, ban 32, hoa_don 250, chi_tiet_hoa_don 759.
  - `nhan_su`: phong_ban 5, chuc_vu 5, nhan_vien 50, nghi_phep 40.
  - `uv run ruff check .` clean; `uv run pytest`: 120 passed.
- Status: done.

## Phase 4 (part 2): test_ood gold SQL from templates
- Decision with the owner: the gold SQL must not come from an LLM. `generate/ood_templates.py`
  holds hand-written templates per database (SQL with `{slot}` holes plus a plain Vietnamese
  question); `generate/ood_sql.py` fills the slots from real values, runs each query and keeps it
  only if it returns 1 to 30 rows and, for `ORDER BY ... LIMIT k`, rows k and k+1 do not tie.
  An LLM may later rephrase the question, never the SQL. Command: `vitinsql data ood-sql`.
- Dates in questions read as dd/mm/yyyy while the database stores yyyy-mm-dd, on purpose.
- Measured (2026-12-20): `uv run vitinsql data ood-sql` (seed 0, up to 3 instances per template,
  67 templates: ban_hang 23, quan_an 22, nhan_su 22) kept 112: ban_hang 36, quan_an 41,
  nhan_su 35. By class: JOIN 21, AGG_ONLY 19, SELECT_WHERE 18, GROUP_BY 9, ORDER_LIMIT 9,
  SET_OP 9, NESTED 8, GROUP_HAVING 7, JOIN_ORDER 6, SIMPLE 6. 3 instances dropped as empty.
  Templates that were always empty or tied were replaced or removed.
  `uv run ruff check .` clean; `uv run pytest`: 128 passed.

## Phase 4 (part 3): DeepSeek rephrasing and round-trip check
- `llm/client.py`: DeepSeek client (OpenAI format, non-thinking mode) that writes every call to
  `data/cost_ledger.jsonl` from the API's `usage` and refuses a call once the recorded spend would
  reach `stop_at_usd`. Model ids and peak prices verified on 2026-12-20 on DeepSeek's pricing page
  and stored in `configs/providers.yaml`; off-peak = half price. The budget is set by the owner
  in `configs/budget.local.yaml` (local only, not committed).
- `vitinsql data ood-rephrase`: the LLM rewrites each template question (2 variants per query,
  each in a different style) from the template question and the gold SQL; the SQL is never
  changed. A rewrite is rejected (template question kept) if it drops a slot value.
- `vitinsql data ood-roundtrip`: `deepseek-v4-pro` writes SQL from schema + rewritten question;
  the result is graded against the gold. Flags: `ok`, `ok_lenient` (gold columns plus extra
  columns or duplicate rows), `review`. Flags only order the owner's review; nothing is dropped
  for a model failure, which would bias `test_ood` towards questions LLMs find easy.
- A first pass with `deepseek-flash` (100 questions) changed little and once turned "which
  category" into "which dish"; it was set aside and `deepseek-v4-pro` used instead.
- The round trip exposed a template error (`ns_above_avg` returned salaries the question did not
  ask for); the SQL was fixed and checks re-graded from the stored model SQL, no new calls.
- Measured (2026-12-20, all calls off-peak), from the ledger:
  - flash rephrase: 103 calls; v4-pro rephrase: 234 calls; v4-pro round trip: 228 calls.
  - 224 questions (112 queries x 2): 216 rewrites accepted, 8 kept the template question.
  - Round trip: ok 159, ok_lenient 53, review 12. Of the 12, Claude reads 3 as real meaning
    drift, 1 as borderline, 8 as fine questions the checking model got wrong (5 of them T-SQL
    `N'...'` literals, invalid in SQLite).
  - `uv run ruff check .` clean; `uv run pytest`: 141 passed.

## Phase 4 (part 4): two more databases, review gate, final build
- Why: with 112 distinct gold queries the 95% interval of an accuracy near 70% is about +-8
  points (binomial estimate, the two variants of a query are not independent), too wide to
  compare SFT, GRPO and distillation. More queries and more domains narrow it.
- New databases (7 tables each, fixed seeds, old databases unchanged):
  - `truong_hoc`: khoa 4, giang_vien 12, lop 8, sinh_vien 80, mon_hoc 12, lop_hoc_phan 22,
    dang_ky 339 (many-to-many; `diem` REAL, NULL for the current term: 132 rows).
  - `thu_vien`: the_loai 6, tac_gia 14, sach 18, sach_tac_gia 20 (many-to-many), ban_doc 50,
    thu_thu 4, phieu_muon 220 (17 still out, `ngay_tra` NULL). Real book titles and authors as
    bibliographic facts; readers and staff are random names.
  - Both repeat column names across tables (`ho_ten`, `ma_khoa`) on purpose.
- Template rules tightened after reading the new items: a tie anywhere in the first k+1 ordered
  rows (not only at the cut) drops an instance, since the grader compares ordered rows in order;
  full ORDER BY without LIMIT needs distinct keys; set-operation slots marked `symmetric` do not
  produce "A and B" and "B and A" twice. The 112 earlier queries were unaffected (checked).
- Review gate: `configs/test_ood_review.yaml` holds Claude's proposals (6 rewrites to replace by
  the template question, notes for all 17 flagged items); `vitinsql data ood-review` writes the
  sheet (17 flagged + 8 random per database); `vitinsql data ood-build` refuses to run until the
  owner sets `reviewed_by_owner: true`. Gold SQL in the final file always comes from the
  template candidates, never from a copy.
- Measured (2026-12-20):
  - `uv run vitinsql data ood-sql`: 210 gold queries from 133 templates (ban_hang 36,
    quan_an 41, nhan_su 35, truong_hoc 52, thu_vien 46). By class: JOIN 41, SELECT_WHERE 31,
    AGG_ONLY 28, SET_OP 21, JOIN_ORDER 18, GROUP_BY 15, GROUP_HAVING 15, ORDER_LIMIT 15,
    NESTED 14, SIMPLE 12.
  - 420 questions (2 per query): 407 rewrites accepted, 13 kept the template question.
  - Round trip: ok 306, ok_lenient 97, review 17; Claude reads 6 of the 17 as meaning drift.
  - DeepSeek calls from the ledger, all off-peak: flash rephrase 103, v4-pro rephrase 430,
    v4-pro round trip 424.
  - `uv run ruff check .` clean; `uv run pytest`: 148 passed.
- Owner review (2026-12-20): agreed with all 17 proposals; `quan_an-024-v1` also goes back to
  the template question (7 replaced in total). Two sampled items the owner questioned were kept:
  `ban_hang-009-v1` ("cạn kiệt" means out of stock now, as the gold SQL does) and
  `ban_hang-034-v2` (a customer with only cancelled orders has not bought; no such customer
  exists in `ban_hang`, so the gold result is the same under either reading).
- `uv run vitinsql data ood-build`: `data/processed/test_ood.jsonl`, 420 questions on 210 gold
  queries (ban_hang 72, quan_an 82, nhan_su 70, truong_hoc 104, thu_vien 92);
  translation_method deepseek-v4-pro-rephrase 400, template 20.
- SFT v1 on test_ood (`notebooks/03_eval_ood.ipynb`, Kaggle T4, 2026-12-20): SFT v1 190/420 =
  45.2%, base Qwen3.5-2B 158/420 = 37.6% (dev: 68.1% vs 47.1%). SFT loses to the base on JOIN
  (32.9% vs 51.2%) and GROUP_BY (20.0% vs 30.0%); 21 SFT answers are wrong only by column
  order (Spider's `SELECT COUNT(*), x` habit; 211/420 = 50.2% if column order were ignored, not
  used as the headline). Details: `docs/results/test-ood-sft-v1.md`.
- Bug found on the way: the first run gave SFT 8.8%. Qwen3.5's config eos is <|endoftext|>,
  the SFT answer ends with <|im_end|>, so the reloaded adapter never stopped and the extractor
  took the last, truncated block. Same 100 dev questions: 63 right when graded right after
  training, 15 after reloading. `make_hf_generate` now stops on both tokens; base and earlier
  dev numbers were unaffected (no format errors).
- Grader change (owner decision, 2026-12-20): column order no longer counts, like Spider's
  official script (`SELECT city, COUNT(*)` equals `SELECT COUNT(*), city`); duplicate rows still
  count. `results_match(..., column_order_matters=False)` is used only by the grader; the data
  checks (`data/normalize.py`, round trip) keep the strict default. `vitinsql regrade` grades the
  SQL stored in a report again, no model run. All four reports regraded (no answer went from
  right to wrong):
  - dev baseline 464 -> 492/985 (47.1% -> 49.9%), dev SFT v1 671 -> 697/985 (68.1% -> 70.8%);
  - test_ood baseline 158 -> 160/420 (37.6% -> 38.1%), test_ood SFT v1 190 -> 211/420
    (45.2% -> 50.2%). On test_ood SFT GROUP_BY goes 20.0% -> 73.3%; JOIN stays below the base
    (35.4% vs 51.2%).
  - One dev baseline answer changed error type only (no_such_column on Kaggle, timeout locally:
    the local SQLite accepts the correlated column); wrong both times.
- Independent check of test_ood with OpenAI gpt-6-luna (owner's key and choice, 2026-12-20).
  Used only to check questions, never to make training data (OpenAI's terms restrict using its
  output to build competing models). Prices verified on developers.openai.com/api/docs/pricing:
  input $0.10, cached $0.01, output $0.50 per 1M tokens; reasoning effort `none`. Separate
  budget (local file); the ledger now keeps a budget per provider (`spent(provider)`).
  - `uv run vitinsql data ood-roundtrip --provider openai --model luna --in
    data/processed/test_ood.jsonl --out data/processed/test_ood_checked_gpt.jsonl --all`:
    420 calls (about 874 input and 41 output tokens per call).
- Budgets moved out of git (owner decision, 2026-12-20): `configs/providers.yaml` keeps only
  endpoints and public list prices; the amounts live in `configs/budget.local.yaml`
  (git-ignored). Without that file the client refuses every paid call. Budget and spend amounts
  are no longer written in committed files.
  - GPT: ok 323, ok_lenient 81, review 16 (DeepSeek: 306, 97, 17). Both failed 5 (already kept by
    the owner), GPT only 11, DeepSeek only 12.
  - Finding: DeepSeek habitually returns extra columns, so a rewrite that LOST part of the
    question ("được bao nhiêu điểm") still passed as ok_lenient. GPT answers only what is asked
    and caught them.
  - Owner agreed to put 9 more rewrites back to the template question (`009-v1` included, which
    the first review had kept); `010-v1` and `032-v1` stay (GPT guessed a value). test_ood now:
    391 rewrites + 29 template questions, same 210 gold queries.
  - Remeasured on Kaggle (notebook 03 version 3, dataset version 2, 1,039 s): SFT v1 210/420 =
    50.0%, base 160/420 = 38.1%. On the 411 unchanged questions both models gave exactly the
    same answers as version 2 (greedy, stable). Local `vitinsql regrade` gives the same 210/160.
    JOIN is still the one class where SFT loses (34.1% vs 51.2%).

## Phase 5: DeepSeek distillation (SFT v2)

- Order changed with the owner (2026-12-20): distillation first (SFT v2, trained from the base
  model with the same config as v1), then GRPO from the better of v1/v2.
- `vitinsql data distill` (`src/vitinsql/generate/distill.py`): the teacher gets the student's
  exact prompt plus `TEACHER_RULES` (SQLite only, only asked columns, DISTINCT, exact values, no
  guessed ids). Its SQL is graded against the gold result; only a match may replace the gold
  answer, so the teacher can change the style but not the answer. Train data only (the CLI
  refuses `dev`/`test_ood` files). Thinking disabled, temperature 0, max 400 tokens.
- Teacher choice on the same 100 train questions (`--sample 100 --seed 0 --limit 100`):
  - `uv run vitinsql data distill --model flash --sample 100 --limit 100 --out
    data/processed/distill_pick_flash.jsonl`: deepseek-flash 78/100 match (wrong_result 21,
    empty_output 1).
  - same with `--model pro --out data/processed/distill_pick_pro.jsonl`: deepseek-v4-pro
    79/100 (wrong_result 20, empty_output 1).
  - Both match 76, flash only 2, pro only 3, neither 19. Of the matches, 58 (flash) / 59 (pro)
    are written differently from the gold SQL. Most "neither" items are Spider gold quirks (e.g.
    gold `SELECT order_id, COUNT(DISTINCT product_id)` for a question about quantities); those
    keep the gold SQL. `spider-train-04757`: both answered in prose (ambiguous "Clerk").
  - Pro costs about 4.5x flash per question (public list prices) for +1 match: flash chosen as
    the teacher, pending the owner's approval of the full run.
- SFT v2 data and run setup:
  - `uv run vitinsql data build-distill --distill data/processed/distill_deepseek-flash.jsonl`
    writes `data/processed/train_distill.jsonl`: the same 5,071 rows and prompts as
    `train.jsonl`; the answer is the teacher's SQL where it matched, the gold SQL elsewhere;
    `answer_source` (`teacher:<model>` or `gold`) and `answer_sql` record which. `gold_sql` is
    unchanged. All 5,071 gold answers in `train.jsonl` are `format_answer(gold_sql)`, so teacher
    answers use the very same format.
  - `configs/sft_v2.yaml` = `configs/sft.yaml` except `train_file` and `output_dir` (a test
    checks this). Notebook 02 takes `CONFIG = "sft_v2.yaml"`; `scripts/pack_kaggle_data.py`
    adds `train_distill.jsonl` to the Kaggle zip when it exists.
- Full teacher run (owner approved, 2026-12-20):
  `uv run vitinsql data distill --model flash --all --out data/processed/distill_deepseek-flash.jsonl`
  (the 100 trial answers were reused; 5,071 calls in all, all off-peak; about 60 min of calls,
  plus a ~35 min pause while the laptop slept, resumed by itself).
  - Match 4,177/5,071 = 82.4%; wrong_result 797, empty_output 89 (prose answers, none hit the
    400-token limit, median 49 tokens), no_such_column 6, syntax/other 2.
  - Per class: AGG_ONLY 92.7, SIMPLE 91.7, SELECT_WHERE 88.1, ORDER_LIMIT 87.6, JOIN 81.0,
    NESTED 78.5, GROUP_HAVING 76.5, GROUP_BY 74.7, SET_OP 73.0, JOIN_ORDER 69.8 (%).
  - 2,560 of the matches are written differently from the gold SQL.
  - `uv run vitinsql data build-distill --distill data/processed/distill_deepseek-flash.jsonl`:
    5,071 rows, teacher 4,177, gold 894.
- Notebook 03 takes `CONFIG` too: it finds the adapter by `cfg.output_dir.name`
  (`vitinsql-2b-sft` or `vitinsql-2b-sft-v2`), names the report after the run, and
  `RUN_BASE = False` skips the already measured base model.
- SFT v2 trained on Kaggle (`02b-sft-v2-distill-vitinsql`, T4, same docker image as v1): 4,819
  samples kept (252 too long), 2 epochs, 604 steps, 12,750 s, train_loss 0.107, peak 9.9 GB.
  Output downloaded with `kaggle kernels output ... --page-size 200 --file-pattern ...` (the
  default page of 20 files only held the cloned repo).
  - dev: 704/985 = 71.5% (v1 697 = 70.8%); 95 items only v2, 88 only v1. SET_OP 53.5 -> 38.0,
    JOIN_ORDER 54.8 -> 38.7, JOIN 59.2 -> 64.8, SIMPLE 73.0 -> 89.2. `docs/results/sft-v2.md`.
  - Cause of the SET_OP drop: the teacher rewrote 213 of the 333 SET_OP train answers without
    INTERSECT/UNION/EXCEPT (same result on the train DB, so they passed the filter); v2 learned
    to avoid set operations.
  - test_ood (`03b-eval-test-ood-sft-v2-vitinsql`, 553 s, base skipped): 270/420 = 64.3% (v1
    210 = 50.0%, base 160 = 38.1%); local `vitinsql regrade --db-root data/custom_dbs` gives the
    same 270. Template questions 55.2% (v1 41.4%), rewrites 65.0% (v1 50.6%). JOIN 34.1 -> 65.9,
    no_such_column 74 -> 35. `docs/results/test-ood-sft-v2.md`.
- SFT v2.1 preparation (2026-12-25, branch `feat/distill-v2.1`; not trained yet):
  - `TEACHER_RULES` gained a set-operation rule; a teacher answer is now `acceptable` only if it
    matches AND keeps every INTERSECT/UNION/EXCEPT of the gold SQL. `data distill --redo-from`
    asks the unacceptable ones again; `data build-distill` takes several `--distill` files (first
    acceptable answer wins). `configs/sft_v2_1.yaml` has its own train file and output.
  - The v2 train file was built before this filter (commit `521c4a0`): running `build-distill`
    today on the same distill file gives different rows.
  - 1,107 of 5,071 flash answers are not acceptable: 804 wrong without a set operation, 90 wrong
    with one, 213 right but without the gold's set operation (EXCEPT 101, INTERSECT 98, UNION 14).
  - Trial on 94 of them (`--redo-from data/processed/distill_deepseek-flash.jsonl --sample 460
    --limit 100`): flash 11 acceptable; v4-pro on the other 83: 11 more. Of the 11 "right but
    dropped" ones, flash fixed 6 and pro 1.
  - Finding: many dropped set operations are good SQL (NOT IN for EXCEPT, two joins for
    INTERSECT). On dev, of the 19 SET_OP items v2 lost against v1, 14 are INTERSECT, 3 EXCEPT,
    2 UNION; on test_ood SET_OP rose (13 -> 16 of 42). So the filter may be too strict.
- SFT v2.1 data (2026-12-25): the filter now requires only INTERSECT to be kept.
  - `uv run vitinsql data distill --model flash --redo-from
    data/processed/distill_deepseek-flash.jsonl --dropped-only --limit 100 --out
    data/processed/distill_v21_intersect_flash.jsonl`: 98 asked, 96 match, 78 keep INTERSECT.
  - same with `--model pro --redo-from data/processed/distill_v21_intersect_flash.jsonl --out
    data/processed/distill_v21_intersect_pro.jsonl` (no `--dropped-only`): 20 asked, 2 more.
  - `uv run vitinsql data build-distill` with the three `--distill` files (first flash run,
    intersect flash, intersect pro) and `--out data/processed/train_distill_v2_1.jsonl`: teacher
    4,159, gold 912. Only 98 rows differ from v2 (78 flash, 2 pro, 18 gold); INTERSECT is kept
    in 133/133 answers (v2: 35/133).
  - Training started on Kaggle: `02c-sft-v2-1-distill-vitinsql`; then test_ood with
    `03c-eval-test-ood-sft-v2-1-vitinsql`.
- Asked the rest of the rejected answers again (owner, 2026-12-26), as separate data (v2.2, not
  trained): the earlier trial and INTERSECT answers were merged into `distill_redo_flash.jsonl`
  and `distill_redo_pro.jsonl`, then
  `uv run vitinsql data distill --model flash --redo-from data/processed/distill_deepseek-flash.jsonl
  --all --out data/processed/distill_redo_flash.jsonl` (811 new, 67 acceptable) and
  `--model pro --redo-from data/processed/distill_redo_flash.jsonl --all --out
  data/processed/distill_redo_pro.jsonl` (744 new, 105 acceptable).
  - `data build-distill` (first flash run, redo flash, redo pro) to
    `data/processed/train_distill_v2_2.jsonl`: teacher 4,347 (flash 4,230, pro 117), gold 724.
    176 rows differ from v2.1, all gold -> teacher; INTERSECT still 133/133.
  - `remaining` of `data distill` could go negative when the output file held other ids: fixed.
- SFT v2.1 results (2026-12-26). Trained on Kaggle (`02c-sft-v2-1-distill-vitinsql`, T4, same docker
  image): 4,819 samples, 604 steps, 11,968 s, train_loss 0.106, peak 14.4 GB (v2: 9.9 GB with the
  same settings; cause not known).
  - dev: 718/985 = 72.9% (v2 704, v1 697); against v2, 33 gained and 19 lost (sign test p = 0.07).
    INTERSECT items: 21/34 right (v2 13, v1 23). SET_OP 38.0 -> 47.9. `docs/results/sft-v2.1.md`.
  - test_ood (`03c-eval-test-ood-sft-v2-1-vitinsql`, 592 s): 279/420 = 66.4% (v2 270, v1 210);
    25 gained, 16 lost (p = 0.21). INTERSECT items: 11/20 (v2 2, v1 2). SET_OP 38.1 -> 57.1,
    GROUP_BY 70.0 -> 53.3 (n = 30). `docs/results/test-ood-sft-v2.1.md`.
  - Local `vitinsql regrade` gives the same counts for both. Outside the INTERSECT items, both
    sets together gained 41 and lost 35: no clear change there.
- More train data for SFT v3, source A (2026-12-26): ViSpider has 2,165 train samples translated by
  GPT, which we do not use. Their English questions and SQL are Spider's own, so DeepSeek translates
  them again (`data translate`; the GPT text is never read). 1,969 have a gold result, 829 use JOIN;
  none needs a new database.
  - Trial: `uv run vitinsql data translate --model flash --sample 105 --limit 100 --out
    data/processed/train_extra_trial.jsonl`: 97 translated, 1 rejected (lost a value).
    Then `uv run vitinsql data distill --model flash --in data/processed/train_extra_trial.jsonl
    --limit 100 --out data/processed/distill_extra_flash.jsonl`: the teacher, seeing only the
    Vietnamese question, matches gold on 81 of 96 = 84.4% (82.4% on the current train set).
  - Read all 15 misses: about 3 come from an ambiguous translation ("so can ho", "khac nhau",
    "ten"); the rest are Spider quirks or questions with several fair answers. The translation
    prompt now names these three cases.
- GRPO trial on Kaggle (`04-grpo-smoke-vitinsql`, T4, `notebooks/04_grpo.ipynb` with `SMOKE = True`,
  2026-12-26), from the SFT v2.1 adapter:
  - `uv run vitinsql data build-rl`: 4,676 of 5,071 train questions kept (335 with an empty/NULL/0
    gold result, 46 duplicates, 14 on a 317 MB database). 3,957 fit in 2,048 prompt tokens.
  - First run (prompts up to 1,536 tokens) stopped at step 1: transformers 5.2.0 reuses Qwen3.5's
    `rope_deltas` of the last `generate` batch. Fixed by `forget_rope_deltas`.
  - Probe of that run, 120 questions x 4 sampled answers: 413/480 right; 85 questions all right, 28
    mixed, 7 none right. Only mixed ones give GRPO a clear signal.
  - Second run (prompts up to 2,048 tokens): probe of 48 questions 137/192 right, 17 mixed; then 10
    steps of 16 answers in 411 s, peak 11.2 GB, adapter weights changed, no answer cut off. This
    only shows that it runs: 10 steps and 20 dev questions say nothing about quality.
- SFT v3 data, source A in full (owner approved, 2026-12-26; not trained yet):
  - `uv run vitinsql data translate --model flash --all`: 1,969 translated in all, 20 rejected (19 lost
    a value, 1 used a column name). The first try died on a DeepSeek 504 before any answer; the client
    now retries 6 times.
  - `uv run vitinsql data distill --model flash --in data/processed/train_extra.jsonl --all --out
    data/processed/distill_extra_flash.jsonl`: 1,676 of 1,949 match = 86.0%, 1,665 acceptable.
  - `uv run vitinsql data add-extra --extra data/processed/train_extra.jsonl --distill
    data/processed/distill_extra_flash.jsonl --out data/processed/train_distill_v3.jsonl`: 6,698 rows =
    5,071 of v2.1 + 1,627 new (284 not verified and 38 duplicates left out). New rows with JOIN: 641
    (159 with two or more); JOIN_ORDER 126 -> 179. No database shared with dev.
  - `configs/sft_v3.yaml` = v2.1 settings with this train file.
- More train data, source B: new join questions (`src/vitinsql/generate/synth.py`, trial, 2026-12-26).
  DeepSeek writes 5 question + SQL pairs per call, for one of six join shapes on one train database;
  local checks (runs, shape, non-trivial result, values named in the question, not in train), then
  `data distill` answers from the question alone and must get the same result.
  - `uv run vitinsql data synth --model <m> --calls 10` then `data distill --model flash`, 50 pairs per
    model on the same jobs. First prompt: flash 27/50 usable, pro 18/50; many answers had no join, and
    flash added "sorted by ..., first 5" to nearly every question.
  - After asking for a needed join, sorting only when the shape needs it, and skipping empty tables:
    flash 35/50, pro 29/50. Flash is chosen: more usable pairs at a lower price. Its 10 calls start
    the full run (`data/processed/synth_raw.jsonl`).
- Source B in full (owner approved, 2026-12-26; not trained yet): `data synth --model flash --calls 430`,
  then `data distill --model flash --in data/processed/train_synth.jsonl --all --out
  data/processed/distill_synth_flash.jsonl`.
  - 2,150 pairs written, 1,713 pass the local checks, 1,418 = 66% get the same result from the
    question alone. By shape: sort 293/360, having 267/355, top 262/360, group 243/360, 3+ tables
    241/360, nested 112/355. They cover 136 databases, at most 24 per database.
  - `data add-extra --base data/processed/train_distill_v3.jsonl --extra data/processed/train_synth.jsonl
    --distill data/processed/distill_synth_flash.jsonl --out data/processed/train_distill_v3_join.jsonl`:
    8,116 rows; JOIN_ORDER 179 -> 734. In 141 of the new rows the teacher found an answer without a
    join and that shorter SQL is the one kept.
  - Known limit: the wording is uniform (39% start with "Liet ke" or "Cho biet").
  - `configs/sft_v3.yaml` = source A only (6,698 rows), `configs/sft_v3_1.yaml` = A + B (8,116).
- SFT v3.1 results (2026-12-27). Trained on Kaggle (`02d-sft-v3-1-vitinsql`, T4, same docker image):
  7,761 samples, 972 steps, 18,577 s, train_loss 0.086, peak 14.5 GB.
  - dev: 737/985 = 74.8% (v2.1 718); 50 gained, 31 lost (sign test p = 0.045). `docs/results/sft-v3.1.md`.
  - test_ood (`03d-eval-test-ood-sft-v3-1-vitinsql`): 291/420 = 69.3% (v2.1 279); 42 gained, 30 lost
    (p = 0.20). Both sets together: 92 and 61 (p = 0.015). `docs/results/test-ood-sft-v3.1.md`.
  - JOIN_ORDER barely moved (dev 15 -> 15 of 31, test_ood 10 -> 12 of 36) despite 555 new rows of it.
    INTERSECT on test_ood fell 11 -> 6 of 20: all 6 lost items return the id, alone or with the name.
  - Local `vitinsql regrade` gives the same counts for both.
- GRPO real run sent to Kaggle (`04b-grpo-vitinsql`, 2026-12-27) from the v3.1 adapter: probe all
  4,676 questions for at most 4.5 h, train 300 steps on the mixed ones, then dev. test_ood follows in
  `03e-eval-test-ood-grpo-vitinsql`.
- GRPO results (2026-12-27):
  - Probe: 3,957 questions fit in 2048 tokens, 7,916 s; 2,624 all right, 269 none right, 1,064 mixed.
    Training: 300 steps on the mixed ones, 8,541 s, peak 11.5 GB; mean reward 0.69 (first 50 steps)
    -> 0.81 (last 50).
  - dev: 752/985 = 76.3% (v3.1 737); 23 gained, 8 lost (p = 0.011). `docs/results/grpo.md`.
  - test_ood: 294/420 = 70.0% (v3.1 291); 6 gained, 3 lost (p = 0.51), so no clear change there. Both
    sets together: 29 and 11 (p = 0.006). `docs/results/test-ood-grpo.md`.
  - Local `vitinsql regrade` gives the same counts for both.

## Phase 7: GGUF and offline demo
- GGUF files made and measured on the laptop with `scripts/eval_gguf.py` (2026-12-27): Q8_0 (2.01 GB)
  dev 751/985 = 76.2%, test_ood 297/420 = 70.7%; Q4_K_M (1.29 GB) dev 720 = 73.1%, test_ood 280 = 66.7%.
  Q8_0 is the main file. `docs/results/grpo-gguf.md`.
- Demo page (`src/vitinsql/demo/`, `uv run vitinsql demo --llama-server ... --gguf ...`): a local web
  server on 127.0.0.1, a chat page, and `llama-server` running the GGUF file. `POST /api/ask` with
  `{"db", "question"}` returns the SQL and rows, so another program can use it too.
- Checked on the laptop (RTX 4050 6 GB, Q8_0, 2026-12-27): the prompts equal the evaluated ones for
  420/420 `test_ood` questions; the 20 example questions take 0.3 to 0.9 s each.
- The examples were picked because the model answers them correctly; they are not a measurement. Four
  first choices were replaced: two on `thu_vien` (a wrong column, a needless join) and two with "sau
  nam ..." (after a year), where the SQL also counted that year itself.
- Small talk (`demo/chat.py`): before writing SQL, a second system prompt asks the same model whether
  the message is about data; it counts as small talk only above 0.65 probability. A third prompt
  writes the reply. The SQL prompt is unchanged. Prompt and threshold were tuned on 48 messages, then
  measured on others (Q8_0, ad hoc script, 2026-12-27): `test_ood` 420/420 and 29/30 short data
  questions taken as data, 26/30 small-talk messages taken as small talk; about 0.06 s per message.
- On 60 `test_ood` questions the demo gives the same SQL with and without this change. 4 of the 60
  differ from the saved evaluation answers (42 right against 40), also without the change; the
  evaluation answered 4 questions at a time, which can change the rounding.
- Tables view: a side list and a diagram of the tables with their links (foreign keys), row counts and
  the first 5 rows of the chosen table (`GET /api/tables`). Tables and columns used by the last SQL are
  highlighted.
- Install test from a fresh clone on the same Windows laptop (2027-01-01), with an empty package cache
  (Python 3.14.7): `uv sync`, `data custom-dbs`, tests, and the demo with the model downloaded from Hugging
  Face without signing in (same SHA-256 as the local file). Four data questions and one greeting got
  sensible answers; one hid a tie, because "which author has the most books" used `LIMIT 1`.
  Fixed in the README: `&&` does not work in Windows PowerShell 5.1, and it did not say which
  llama.cpp files to download. Not tested: another machine, Linux, or running without a GPU.

## Phase 8: release
- Version set to 1.0.0 (2027-01-02): `pyproject.toml`, `vitinsql version`, `uv.lock` and `CHANGELOG.md`.
  ruff and pytest pass; the built wheel contains the demo page files.
