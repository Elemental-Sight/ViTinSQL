# ViTinSQL

Vietnamese **Text-to-SQL (SQLite)** with a small (~2B) language model that runs offline on a
6GB laptop GPU. Pipeline: SFT on published Vietnamese Text-to-SQL data, then GRPO with execution
rewards, then a distillation experiment with DeepSeek as teacher.

> **Tóm tắt (Tiếng Việt):** ViTinSQL huấn luyện một model nhỏ (~2B tham số) chuyển câu hỏi tiếng
> Việt thành câu SQL SQLite, chạy offline trên laptop GPU 6GB. Quy trình gồm SFT, GRPO (thưởng
> tính bằng cách chạy SQL) và distillation từ DeepSeek. Dự án đang ở giai đoạn khởi tạo.

**Status:** Phase 0 (repo scaffolding). No results yet. Every number in this README will come
from a real run, with the command to reproduce it.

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
