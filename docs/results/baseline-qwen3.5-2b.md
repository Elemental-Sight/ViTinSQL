# Baseline: Qwen3.5-2B chưa huấn luyện (zero-shot)

Đo trên `dev_in_domain` (985 câu, 20 database Spider dev), chạy greedy, không bật thinking.

**EX = 492 / 985 = 49,9%** (Execution Accuracy, bộ chấm bỏ qua thứ tự cột).

Ngày 20/12/2026 bộ chấm đổi sang bỏ qua thứ tự cột, giống bộ chấm chính thức của Spider. Các câu
SQL dự đoán được chấm lại bằng `vitinsql regrade`, không chạy lại model. Theo cách chấm cũ (so cả
thứ tự cột), số này là 464 / 985 = 47,1%.

## Theo lớp SQL

| Lớp | Đúng / Tổng | EX |
| --- | --- | --- |
| AGG_ONLY | 127 / 176 | 72,2% |
| SELECT_WHERE | 65 / 105 | 61,9% |
| JOIN | 73 / 142 | 51,4% |
| ORDER_LIMIT | 45 / 95 | 47,4% |
| GROUP_BY | 86 / 186 | 46,2% |
| GROUP_HAVING | 29 / 63 | 46,0% |
| SIMPLE | 16 / 37 | 43,2% |
| NESTED | 30 / 79 | 38,0% |
| JOIN_ORDER | 8 / 31 | 25,8% |
| SET_OP | 13 / 71 | 18,3% |

## Loại lỗi (493 câu sai)

| Loại | Số câu |
| --- | --- |
| wrong_result (chạy được, kết quả khác) | 281 |
| no_such_column | 124 |
| empty_output | 51 |
| no_such_table | 19 |
| other_error | 12 |
| syntax_error | 5 |
| timeout | 1 |

Câu `timeout` (spider-dev-00460) là `no_such_column` khi chấm trên Kaggle; SQLite trên máy chấm
lại chạy được truy vấn con tham chiếu cột bên ngoài và hết giờ. Câu này sai ở cả hai lần.

Theo database: thấp nhất `world_1` 23/116 (20%), `car_1` 24/92 (26%); cao nhất
`employee_hire_evaluation` 29/36 (81%), `singer` 24/30 (80%).

## Cách chạy lại

`notebooks/01_baseline.ipynb` trên Kaggle (T4), đặt `LIMIT = None`, cần dataset `vitinsql-data`
(tạo bằng `uv run python scripts/pack_kaggle_data.py`). Chấm lại báo cáo đã lưu:
`uv run vitinsql regrade --report docs/results/baseline-qwen3.5-2b.json --db-root data/spider/spider_data/database`.
Báo cáo từng câu: `baseline-qwen3.5-2b.json`.
