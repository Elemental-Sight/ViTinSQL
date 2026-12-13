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

## Model and API terms
| Provider | Checked on | Finding |
|---|---|---|
| DeepSeek | 2026-12-13 (owner) | Distillation allowed. Do not use DeepSeek logo. |
| Groq (optional) | not checked | Check before any use. |
| Qwen (student base model) | not checked | Attribute Qwen; confirm model license on its Hugging Face page before release. |

If any restriction is found later, stop and report to the project owner.

## Secrets
API keys live in `.env` only. `.env` is in `.gitignore`; `.env.example` lists variables with
empty values.
