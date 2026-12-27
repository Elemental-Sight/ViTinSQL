# GRPO (từ SFT v3.1) trên `test_ood`

420 câu hỏi trên 210 câu SQL, 5 database tự tạo không có trong dữ liệu train. Greedy, không
thinking, cùng prompt và cùng bộ chấm với các bản trước.

**EX = 294 / 420 = 70,0%** (SFT v3.1: 291 = 69,3%; v2.1: 279 = 66,4%; v1: 210 = 50,0%; gốc: 160 = 38,1%).

So từng câu với v3.1: 6 câu chỉ GRPO đúng, 3 câu chỉ v3.1 đúng (kiểm định dấu hai phía p = 0,51): riêng
bộ này chưa cho thấy khác biệt. Gộp với dev: 29 và 11 (p = 0,006).
Theo 210 câu SQL: đúng cả hai cách hỏi ở 127, một trong hai ở 40, không cái nào ở 43 (v3.1: 124, 43, 43).

## Theo lớp SQL

| Nhóm | n | GRPO | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 89,3% | 87,5% | 91,1% | 76,8% | 67,9% |
| SIMPLE | 24 | 83,3% | 83,3% | 79,2% | 66,7% | 45,8% |
| SELECT_WHERE | 62 | 80,6% | 80,6% | 80,6% | 61,3% | 45,2% |
| ORDER_LIMIT | 30 | 76,7% | 76,7% | 73,3% | 63,3% | 23,3% |
| JOIN | 82 | 73,2% | 70,7% | 68,3% | 34,1% | 51,2% |
| GROUP_BY | 30 | 66,7% | 70,0% | 53,3% | 70,0% | 30,0% |
| GROUP_HAVING | 30 | 66,7% | 70,0% | 63,3% | 40,0% | 13,3% |
| NESTED | 28 | 64,3% | 57,1% | 42,9% | 42,9% | 17,9% |
| SET_OP | 42 | 47,6% | 50,0% | 57,1% | 31,0% | 26,2% |
| JOIN_ORDER | 36 | 36,1% | 33,3% | 27,8% | 22,2% | 13,9% |

INTERSECT (20 câu): GRPO đúng 5, v3.1 đúng 6, v2.1 đúng 11. GRPO không sửa được phần giảm ở v3.1.

## Theo database

| Nhóm | n | GRPO | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- | --- |
| ban_hang | 72 | 83,3% | 80,6% | 81,9% | 61,1% | 40,3% |
| quan_an | 82 | 82,9% | 81,7% | 76,8% | 67,1% | 36,6% |
| nhan_su | 70 | 70,0% | 68,6% | 55,7% | 42,9% | 37,1% |
| truong_hoc | 104 | 67,3% | 68,3% | 71,2% | 46,2% | 48,1% |
| thu_vien | 92 | 51,1% | 51,1% | 47,8% | 35,9% | 27,2% |

## Loại lỗi

| Loại | GRPO | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| wrong_result | 86 | 82 | 79 | 108 | 140 |
| no_such_column | 20 | 27 | 40 | 74 | 81 |
| empty_output | 18 | 19 | 18 | 24 | 34 |
| syntax_error | 2 | 1 | 3 | 0 | 2 |
| other_error | 0 | 0 | 1 | 3 | 3 |
| no_such_table | 0 | 0 | 0 | 1 | 0 |

## Chạy lại

Notebook `03_eval_ood.ipynb` trên output của notebook GRPO, với `output_dir` đổi thành
`outputs/vitinsql-2b-grpo` (trên Kaggle: `03e-eval-test-ood-grpo-vitinsql`). Chấm lại bằng
`vitinsql regrade` với `--db-root data/custom_dbs`: cùng 294.
