# Data

All numbers below come from `uv run vitinsql data build` (about 23 s on the dev laptop,
2026-12-13). Settings live in `configs/data.yaml`. Nothing under `data/` is committed.

## Sources
- **ViSpider** (`hoadm/vispider`, CC BY-SA 4.0): Vietnamese translation of Spider questions, with the
  original gold SQL and a `translation_method` per sample (`human`, `oss`, `gpt`).
- **Spider** SQLite databases (CC BY-SA 4.0), from the official Spider page.
- Derived data is released under CC BY-SA 4.0 with attribution (see `docs/licenses.md`).
- ViBIRD is not used for now: it is optional and needs the large BIRD databases.

## Pipeline (`vitinsql data build`)
1. Load `vispider_train.json` and `vispider_dev.json`.
2. Drop samples with `translation_method = gpt` (license decision).
3. Run every gold SQL on its database; drop samples whose SQL fails, times out, or returns no
   rows. An empty answer cannot tell a right query from a wrong one, and several Spider databases
   have empty tables (`geo`, `scholar`, `academic`, `restaurants`, `imdb`, `yelp` from the
   Spider `train_others` part, and mostly `music_2`).
4. Train only: rewrite the gold SQL with `sqlglot` for one consistent style, and keep the rewrite
   only if it returns the same rows on the real database. Eval gold SQL is never rewritten.
5. Attach chat messages (schema first, then the Vietnamese question; train rows also carry the
   answer in a ```sql block).
6. Check that no `db_id` is in both train and eval (also covered by `tests/test_data.py`).

Outputs in `data/processed/`: `train.jsonl`, `dev_in_domain.jsonl`, `hf/` (Hugging Face
`DatasetDict`), `stats.json`.

## Results

| Split | Loaded | Kept | Databases |
|---|---:|---:|---:|
| `train` | 8,659 | 5,071 | 146 |
| `dev_in_domain` | 1,034 | 985 | 20 |

`train` dropped: `gpt` 2,165, empty gold result 1,422, gold SQL error 1 (kept 5,071).
`dev_in_domain` dropped: empty gold result 49.

| `translation_method` | train kept | dev kept |
|---|---:|---:|
| `human` | 1,251 (24.7%) | 0 |
| `oss` | 3,820 | 985 |

| `sql_class` | train | dev |
|---|---:|---:|
| AGG_ONLY | 728 | 176 |
| GROUP_BY | 862 | 186 |
| GROUP_HAVING | 272 | 63 |
| JOIN | 1,082 | 142 |
| JOIN_ORDER | 126 | 31 |
| NESTED | 344 | 79 |
| ORDER_LIMIT | 490 | 95 |
| SELECT_WHERE | 582 | 105 |
| SET_OP | 333 | 71 |
| SIMPLE | 252 | 37 |

Train SQL style: 4,471 rewritten, 600 already in the target style, 0 rejected by the check.
Samples per train database: median 21, maximum 142 (`college_1`).
Prompt length (system + schema + question + answer, characters): train median 2,429, p95 8,001,
maximum 18,753 (`baseball_1`); dev median 2,215, maximum 6,339. Token counts come later, with the
Qwen tokenizer.

## Things to know
- The nearly empty databases lose most samples (for example `geo` 564 to 75, `restaurants`
  125 to 11), so the model sees fewer questions in the style of `train_others`.
- All dev samples are `oss`: dev cannot measure `human` quality on its own.
- The `test` split of Spider/ViSpider is not used for anything.
