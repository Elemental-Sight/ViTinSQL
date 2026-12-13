# Licenses and terms

Status: **to be verified**. Nothing below is confirmed until a date is filled in.

## Code
Apache License 2.0 (see `LICENSE`).

## Data
| Source | License (expected) | Verified? | Notes |
|---|---|---|---|
| Spider (SQLite DBs) | CC BY-SA 4.0 | TODO | Attribute original authors. Derived data must be CC BY-SA 4.0. |
| BIRD (SQLite DBs) | CC BY-SA 4.0 | TODO | Large (~33GB); download only needed DBs. |
| ViSpider | TODO: check dataset page | **No** | Record `translation_method` (human / GPT / open model). |
| ViBIRD | CC BY-SA 4.0 | TODO | Record `translation_method`. |
| ViText2SQL (VinAI) | Redistribution prohibited | n/a | **Not used** in training or published data. |

## API terms (use of outputs for training)
| Provider | Terms read on (date) | Restriction found |
|---|---|---|
| DeepSeek | TODO | TODO |
| Groq (optional) | TODO | TODO |

If any restriction is found, stop and report to the project owner.

## Secrets
API keys live in `.env` only. `.env` is in `.gitignore`; `.env.example` lists variables with
empty values.
