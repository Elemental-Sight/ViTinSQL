# Licenses and terms

Last updated: 2026-12-13. Items marked "owner-verified" were checked by the project owner and
reported to the agent; the agent has not independently re-read the source pages.

## Decisions (owner-verified, 2026-12-13)
- Use ViSpider / ViBIRD under **CC BY-SA 4.0**, **excluding samples with `translation_method = gpt`**.
- Download the SQLite databases of Spider and BIRD from their original sources.
- Published dataset: **CC BY-SA 4.0**. Code and models: **Apache 2.0**. Data sources stated clearly.
- Attribution required for: Spider, BIRD, ViSpider, ViBIRD (Hugging Face account `hoadm`), Qwen.
- DeepSeek: distillation is allowed. Do not use the DeepSeek logo. Terms checked on 2026-12-13.
- **Do not use ViText2SQL.**

## Code
Apache License 2.0 (see `LICENSE`).

## Data
| Source | License | Status | Notes |
|---|---|---|---|
| Spider (SQLite DBs) | CC BY-SA 4.0 | owner-verified | Attribute original authors. Derived data must be CC BY-SA 4.0. |
| BIRD (SQLite DBs) | CC BY-SA 4.0 | owner-verified | Large (~33GB); download only needed DBs. |
| ViSpider (hoadm) | CC BY-SA 4.0 | owner-verified | Filter out `translation_method = gpt`. Record `translation_method` per sample. |
| ViBIRD (hoadm) | CC BY-SA 4.0 | owner-verified | Same filter and recording as ViSpider. |
| ViText2SQL (VinAI) | Redistribution prohibited | n/a | **Not used** in training or published data. |

## Fonts
| Font | License | Notes |
|---|---|---|
| Be Vietnam Pro (demo page) | SIL OFL 1.1 | Files from `@fontsource/be-vietnam-pro` 5; license text next to them in `src/vitinsql/demo/static/fonts/OFL.txt`. |
| Source Serif 4 (demo page) | SIL OFL 1.1 | Files from fontsource (jsDelivr), weight 400; license text in `OFL-source-serif-4.txt` in the same folder. |

## Model and API terms
| Provider | Checked on | Finding |
|---|---|---|
| DeepSeek | 2026-12-13 (owner) | Output ownership is transferred to the user. Training other models ("model distillation") is explicitly listed as a permitted use of inputs and outputs; no restriction on competing models. Only brand limits: do not use the DeepSeek name or logo to imply partnership or sponsorship. Writing "data generated with the DeepSeek API" is fine. |
| Groq (optional) | 2026-12-13 (owner, partial) | `gpt-oss` models are Apache 2.0. Groq terms still need a full read (owner notes they only forbid using outputs to reverse-engineer Groq's service). Multiple accounts are explicitly forbidden: one account only. Free tier is slow (about 100-200 requests/day per model) and limits may be cut. |
| Qwen3.5-2B (student) | 2026-12-13 (owner) | Apache 2.0. Exact id `Qwen/Qwen3.5-2B`; base variant `Qwen/Qwen3.5-2B-Base`. Fine-tuning and publishing derivatives allowed. |

If any restriction is found later, stop and report to the project owner.

## Secrets
API keys live in `.env` only. `.env` is in `.gitignore`; `.env.example` lists variables with
empty values.
