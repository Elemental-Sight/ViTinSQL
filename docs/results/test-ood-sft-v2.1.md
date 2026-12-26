# SFT v2.1 (distillation, giữ INTERSECT) trên `test_ood`

Cùng bộ test với `test-ood-sft-v2.md`: 420 câu hỏi trên 210 câu SQL, 5 database tự tạo không có
trong dữ liệu train. Greedy, không thinking, cùng prompt và cùng bộ chấm.

| Model | Đúng / 420 | EX |
| --- | --- | --- |
| **SFT v2.1** | **279** | **66,4%** |
| SFT v2 | 270 | 64,3% |
| SFT v1 | 210 | 50,0% |
| Qwen3.5-2B gốc | 160 | 38,1% |

So từng câu với v2: 25 câu chỉ v2.1 đúng, 16 câu chỉ v2 đúng (kiểm định dấu hai phía p = 0,21, chưa
đủ để chắc chắn). So với v1: 96 và 27; so với model gốc: 142 và 23.
Theo 210 câu SQL (mỗi câu có 2 cách hỏi): v2.1 đúng cả hai ở 117, một trong hai ở 45, không cái
nào ở 48 (v2: 110, 50, 50).

## INTERSECT

20 câu có INTERSECT trong gold: v2.1 đúng 11 (18 câu trả lời dùng INTERSECT), v2 đúng 2 (1 câu
dùng), v1 đúng 2 (18 câu dùng). Riêng nhóm này tăng 9 câu, bằng cả mức tăng chung (+9); phần còn
lại tăng giảm bù nhau.

## Theo lớp SQL

| Lớp | n | v2.1 | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 91,1% | 85,7% | 76,8% | 67,9% |
| SELECT_WHERE | 62 | 80,6% | 80,6% | 61,3% | 45,2% |
| SIMPLE | 24 | 79,2% | 79,2% | 66,7% | 45,8% |
| ORDER_LIMIT | 30 | 73,3% | 70,0% | 63,3% | 23,3% |
| JOIN | 82 | 68,3% | 65,9% | 34,1% | 51,2% |
| GROUP_HAVING | 30 | 63,3% | 63,3% | 40,0% | 13,3% |
| SET_OP | 42 | **57,1%** | 38,1% | 31,0% | 26,2% |
| GROUP_BY | 30 | **53,3%** | 70,0% | 70,0% | 30,0% |
| NESTED | 28 | 42,9% | 53,6% | 42,9% | 17,9% |
| JOIN_ORDER | 36 | 27,8% | 19,4% | 22,2% | 13,9% |

GROUP_BY giảm 5 câu (21 xuống 16): trong 6 câu bị mất, 3 câu trả về mã (`ma_lop`) thay vì tên
(`ten_lop`). Lỗi này có ở mọi bản, tính trên cả bộ thì v2.1 không nặng hơn v2 (15 so với 18 câu).
JOIN_ORDER vẫn là lớp yếu nhất.

## Theo nguồn câu hỏi

| Nguồn | n | v2.1 | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| DeepSeek v4-pro diễn đạt lại | 391 | 66,5% | 65,0% | 50,6% | 39,4% |
| Câu hỏi mẫu | 29 | 65,5% | 55,2% | 41,4% | 20,7% |

## Theo database

| Database | n | v2.1 | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| ban_hang | 72 | 81,9% | 77,8% | 61,1% | 40,3% |
| quan_an | 82 | 76,8% | 78,0% | 67,1% | 36,6% |
| truong_hoc | 104 | 71,2% | 64,4% | 46,2% | 48,1% |
| nhan_su | 70 | 55,7% | 54,3% | 42,9% | 37,1% |
| thu_vien | 92 | 47,8% | 48,9% | 35,9% | 27,2% |

## Loại lỗi (141 câu sai, v2: 150)

| Loại | v2.1 | v2 | v1 |
| --- | --- | --- | --- |
| wrong_result | 79 | 92 | 108 |
| no_such_column | 40 | 35 | 74 |
| empty_output | 18 | 22 | 24 |
| syntax_error | 3 | 0 | 0 |
| other_error | 1 | 1 | 3 |
| no_such_table | 0 | 0 | 1 |

## Chạy lại

Notebook `03_eval_ood.ipynb` với `CONFIG = "sft_v2_1.yaml"`, `RUN_BASE = False`, gắn output của
notebook train v2.1 (trên Kaggle: `03c-eval-test-ood-sft-v2-1-vitinsql`, 592 giây). Chấm lại:
`uv run vitinsql regrade --report <report.json> --db-root data/custom_dbs` (cùng 279).
