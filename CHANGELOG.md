# Changelog

## 1.0.0 (2027-01-02)

First release: ask a SQLite database a question in Vietnamese and get the SQL and its result, offline,
on a laptop with a 6 GB GPU.

### Model
- `vitinsql-2b` in GGUF format: 8-bit (2.0 GB, recommended) and 4-bit (1.3 GB), on
  [Hugging Face](https://huggingface.co/Duy007/vitinsql-2b-gguf).
- Trained from Qwen3.5-2B on data distilled from DeepSeek, then with GRPO.
- The 8-bit file answers 70.7% of 420 questions on five unseen Vietnamese databases correctly, against
  38.1% for the base model. On 985 Spider questions it is 76.2% against 49.9%.

### Demo
- Offline chat page (`vitinsql demo`) that shows the SQL, the result table and a diagram of the tables.
- Works with your own SQLite files, which are only opened for reading.

### Data and evaluation
- Five Vietnamese sample databases and `test_ood`, 420 questions never used for training.
- Grader that runs both queries and compares their results, with reports for every question in
  `docs/results/`.
- Code to rebuild the data and the Kaggle notebooks used for training.

### Known limits
- About 3 in 10 answers are wrong on a new database, and most wrong queries still run.
- Weakest at joins combined with sorting and at set operations such as `INTERSECT`.
- A question about "the most" can return one row when several are tied.
- SQLite only. Each training round was run once, and the demo was tested on one Windows laptop.

## 0.0.1 (2026-12-13)
- Repository scaffolding.
