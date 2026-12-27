# ViTinSQL

Vietnamese **Text-to-SQL (SQLite)** with a small (~2B) language model that runs offline on a
6GB laptop GPU. Pipeline: SFT on published Vietnamese Text-to-SQL data, then distillation with
DeepSeek as teacher (SQL kept only if it runs to the right result), then GRPO with execution
rewards.

> **Tóm tắt (Tiếng Việt):** ViTinSQL huấn luyện một model nhỏ (~2B tham số) chuyển câu hỏi tiếng
> Việt thành câu SQL SQLite, chạy offline trên laptop GPU 6GB. Quy trình gồm SFT, distillation từ
> DeepSeek, rồi GRPO (thưởng tính bằng cách chạy SQL).

**Status:** Phase 5 (distillation). Results so far, Execution Accuracy:

| Model | `dev_in_domain` (985, Spider DBs) | `test_ood` (420, new DBs) |
| --- | --- | --- |
| Qwen3.5-2B, no training | 49.9% | 38.1% |
| SFT v1 (LoRA) | 70.8% | 50.0% |
| SFT v2 (LoRA, DeepSeek distillation) | 71.5% | 64.3% |
| SFT v2.1 (v2 data, INTERSECT answers fixed) | 72.9% | 66.4% |
| SFT v3.1 (v2.1 data + 3,045 new questions) | 74.8% | 69.3% |
| GRPO from SFT v3.1 (execution reward) | 76.3% | 70.0% |

Details and how to reproduce: [docs/results/](docs/results/). Every number comes from a real
run, with the command to reproduce it.

## Install

```bash
uv sync
uv run vitinsql --help
```

Copy `.env.example` to `.env` and fill in your keys (never commit `.env`).

## Roadmap

See [docs/devlog.md](docs/devlog.md) for progress and [AGENTS.md](AGENTS.md) for the project
rules and phase plan.

## License

Code: Apache 2.0. Derived datasets: CC BY-SA 4.0 (see [docs/licenses.md](docs/licenses.md)).
