<div align="center">

<img src="docs/images/logo.svg" width="72" alt="">

# ViTinSQL

### Ask your database in Vietnamese. Get the SQL and the answer, offline.

A small language model (2B parameters) that turns Vietnamese questions into SQL<br>
on a laptop with a 6 GB GPU. No internet, no API fees, and your data stays on your machine.

<sub>The name: <b>Vi</b>etnamese + <b>Tin</b>y + <b>SQL</b></sub>

[![CI](https://github.com/Elemental-Sight/ViTinSQL/actions/workflows/ci.yml/badge.svg)](https://github.com/Elemental-Sight/ViTinSQL/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-0d6656)](LICENSE)
[![Model on Hugging Face](https://img.shields.io/badge/model-Hugging%20Face-f0b429)](https://huggingface.co/Duy007/vitinsql-2b-gguf)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-566b65)

**English** | [Tiếng Việt](README.vi.md)

[Try it](#try-it) · [Results](#results) · [How it was built](#how-it-was-built) · [Limits](#limits)

<img src="docs/images/demo.gif" width="840" alt="A question typed in Vietnamese is answered with a table and its SQL, then a diagram shows the tables that were used">

</div>

In the clip, the question is *Liệt kê tên và giá các sản phẩm thuộc danh mục Laptop* ("List the names and
prices of products in the Laptop category"). The model joins two tables to answer it:

```sql
SELECT s.ten_san_pham, s.gia
FROM san_pham s
JOIN danh_muc d ON s.ma_danh_muc = d.ma_danh_muc
WHERE d.ten_danh_muc = 'Laptop'
```

Recorded on the laptop itself, with the real waiting time: about one second.

## What you get

- **An answer you can check.** Every result comes with its SQL, and values taken from your question
  are highlighted.
- **A map of your data.** See how the tables are linked and which ones the last query used.
- **Your own databases.** Point it at a folder of SQLite files. They are opened read-only.
- **The full recipe.** Data scripts, training notebooks, reports for every test question, and a log of
  what did not work.

## Results

<div align="center">
<img src="docs/images/results-en.svg" width="780" alt="Correct answers on unseen databases rise from 38.1% before training to 70.7% for the final 8-bit version">
</div>

An answer counts as correct when the model's SQL returns the same result as the reference SQL.
Differences of a point or two are within noise. What changed in each round is told in the
[training story](docs/training-story.md).

<details>
<summary>All numbers, including the Spider databases</summary>

| Model | Unseen Vietnamese databases (420 questions) | Spider databases (985 questions) |
| --- | --- | --- |
| Before training (Qwen3.5-2B) | 38.1% | 49.9% |
| Round 1: published data (SFT v1) | 50.0% | 70.8% |
| Round 2: distilled answers (SFT v2) | 64.3% | 71.5% |
| Round 3: `INTERSECT` repaired (SFT v2.1) | 66.4% | 72.9% |
| Round 4: more join questions (SFT v3.1) | 69.3% | 74.8% |
| Round 5: reinforcement learning (GRPO) | 70.0% | 76.3% |
| **Final: 8-bit, 2 GB, on the laptop** | **70.7%** | **76.2%** |
| 4-bit, 1.3 GB, on the laptop | 66.7% | 73.1% |

These are our own test sets and grader (column order is ignored), so do not compare them with
published Spider scores. Reports for every question are in [docs/results/](docs/results/).

</details>

## Try it

You need three things:

- [uv](https://docs.astral.sh/uv/), which installs Python and the libraries
- [llama.cpp b13727](https://github.com/ggml-org/llama.cpp/releases/tag/b13727), which runs the model.
  On Windows with an NVIDIA GPU, download `llama-b13727-bin-win-cuda-12.4-x64.zip` and
  `cudart-llama-bin-win-cuda-12.4-x64.zip`, then unzip both into the same folder. On other machines, pick
  the file for your system (not tested)
- `vitinsql-2b-grpo-Q8_0.gguf` (2 GB) from [Hugging Face](https://huggingface.co/Duy007/vitinsql-2b-gguf)

```bash
git clone https://github.com/Elemental-Sight/ViTinSQL
cd ViTinSQL
uv sync
uv run vitinsql data custom-dbs     # builds five sample databases
uv run vitinsql demo --llama-server path/to/llama-server --gguf path/to/vitinsql-2b-grpo-Q8_0.gguf
```

On Windows the program is `llama-server.exe`. A chat page opens in your browser. Two useful options:

- `--db-root folder/with/sqlite/files` to ask about your own data
- `--gpu-layers 0` to run without a GPU (slower, not measured)

## How it was built

Qwen3.5-2B was fine-tuned on data distilled from DeepSeek, then trained with reinforcement learning (GRPO)
and compressed to 8-bit. It took five rounds of reading wrong answers and fixing their cause. Three findings
mattered most:

- **Published data taught bad habits.** After round 1, joins were *worse* than before training (51% to 34%
  correct). Keeping the questions but letting DeepSeek rewrite the answers brought them to 66%.
- **The teacher had a blind spot.** DeepSeek avoids `INTERSECT`, so the model did too. Changing 98 of 5,071
  answers took those questions from 2 to 11 correct out of 20.
- **Reinforcement learning helped only a little.** It trained on the 1,064 questions the model got right
  some of the time, and added 3 correct answers on unseen databases and 15 on Spider.

**[Read the full training story](docs/training-story.md)**: every round, what did not work, and how the
model is tested. The training set has 8,116 questions on 146 databases. Testing uses
1,405 questions on 25 other databases. Training ran on free Kaggle GPUs.

## Limits

- **About 3 in 10 answers are wrong on a new database**, and most wrong queries still run. Check the
  SQL before relying on a number.
- It is weakest at joins combined with sorting (12 of 36 correct) and set operations such as
  `INTERSECT` (20 of 42).
- It writes SQLite only and does not remember earlier questions.

## Development

```bash
uv run ruff check . && uv run pytest     # no GPU or API key needed
```

Training notebooks are in [notebooks/](notebooks/). To rebuild the data, see [docs/data.md](docs/data.md).

## License

Code and model: Apache 2.0. Derived datasets: CC BY-SA 4.0. Sources and terms are in
[docs/licenses.md](docs/licenses.md).
