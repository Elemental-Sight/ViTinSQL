# Baseline: Qwen3.5-2B chưa huấn luyện (zero-shot)

Đo trên `dev_in_domain` (985 câu, 20 database Spider dev), chạy greedy, không bật thinking.

**EX = 464 / 985 = 47,1%** (Execution Accuracy).

## Theo lớp SQL

| Lớp | Đúng / Tổng | EX |
| --- | --- | --- |
| AGG_ONLY | 124 / 176 | 70,5% |
| SELECT_WHERE | 63 / 105 | 60,0% |
| JOIN | 72 / 142 | 50,7% |
| ORDER_LIMIT | 44 / 95 | 46,3% |
| GROUP_HAVING | 29 / 63 | 46,0% |
| SIMPLE | 16 / 37 | 43,2% |
| NESTED | 30 / 79 | 38,0% |
| GROUP_BY | 65 / 186 | 34,9% |
| JOIN_ORDER | 8 / 31 | 25,8% |
| SET_OP | 13 / 71 | 18,3% |

## Loại lỗi (521 câu sai)

| Loại | Số câu |
| --- | --- |
| wrong_result (chạy được, kết quả khác) | 309 |
| no_such_column | 125 |
| empty_output | 51 |
| no_such_table | 19 |
| other_error | 12 |
| syntax_error | 5 |

Theo database: thấp nhất `world_1` 23/116 (20%), `car_1` 23/92 (25%); cao nhất `singer` 23/30 (77%),
`flight_2` 38/50 (76%).

## Cách chạy lại

`notebooks/01_baseline.ipynb` trên Kaggle (T4), đặt `LIMIT = None`, cần dataset `vitinsql-data`
(tạo bằng `uv run python scripts/pack_kaggle_data.py`). Báo cáo từng câu: `baseline-qwen3.5-2b.json`.
