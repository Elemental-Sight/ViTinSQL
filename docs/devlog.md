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
