# SFT v3.1 trên `test_ood`

420 câu hỏi trên 210 câu SQL, 5 database tự tạo không có trong dữ liệu train. Greedy, không
thinking, cùng prompt và cùng bộ chấm với các bản trước.

**EX = 291 / 420 = 69,3%** (v2.1: 279 = 66,4%; v1: 210 = 50,0%; gốc: 160 = 38,1%).

So từng câu với v2.1: 42 câu chỉ v3.1 đúng, 30 câu chỉ v2.1 đúng (kiểm định dấu hai phía p = 0,20,
riêng bộ này chưa đủ để chắc chắn). Gộp với dev: 92 và 61 (p = 0,015).
Theo 210 câu SQL: đúng cả hai cách hỏi ở 124, một trong hai ở 43, không cái nào ở 43 (v2.1: 117, 45, 48).

## Theo lớp SQL

| Nhóm | n | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 87,5% | 91,1% | 76,8% | 67,9% |
| SIMPLE | 24 | 83,3% | 79,2% | 66,7% | 45,8% |
| SELECT_WHERE | 62 | 80,6% | 80,6% | 61,3% | 45,2% |
| ORDER_LIMIT | 30 | 76,7% | 73,3% | 63,3% | 23,3% |
| JOIN | 82 | 70,7% | 68,3% | 34,1% | 51,2% |
| GROUP_BY | 30 | 70,0% | 53,3% | 70,0% | 30,0% |
| GROUP_HAVING | 30 | 70,0% | 63,3% | 40,0% | 13,3% |
| NESTED | 28 | 57,1% | 42,9% | 42,9% | 17,9% |
| SET_OP | 42 | 50,0% | 57,1% | 31,0% | 26,2% |
| JOIN_ORDER | 36 | 33,3% | 27,8% | 22,2% | 13,9% |

## Theo số JOIN trong gold

| Số JOIN | n | v3.1 | v2.1 |
| --- | --- | --- | --- |
| 0 | 240 | 193 | 189 |
| 1 | 104 | 68 | 53 |
| 2 trở lên | 76 | 30 | 37 |

(INTERSECT của hai câu có JOIN được đếm là 2.)

## INTERSECT giảm

20 câu có INTERSECT: v3.1 đúng 6, v2.1 đúng 11. Cả hai bản đều dùng INTERSECT ở 18 câu. Cả 6 câu bị
mất đều vì v3.1 trả về mã (`ma_mon`, `ma_khach_hang`), thay cho tên hoặc kèm theo tên.

## Theo database

| Nhóm | n | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| quan_an | 82 | 81,7% | 76,8% | 67,1% | 36,6% |
| ban_hang | 72 | 80,6% | 81,9% | 61,1% | 40,3% |
| nhan_su | 70 | 68,6% | 55,7% | 42,9% | 37,1% |
| truong_hoc | 104 | 68,3% | 71,2% | 46,2% | 48,1% |
| thu_vien | 92 | 51,1% | 47,8% | 35,9% | 27,2% |

## Loại lỗi

| Loại | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- |
| wrong_result | 82 | 79 | 108 | 140 |
| no_such_column | 27 | 40 | 74 | 81 |
| empty_output | 19 | 18 | 24 | 34 |
| syntax_error | 1 | 3 | 0 | 2 |
| other_error | 0 | 1 | 3 | 3 |
| no_such_table | 0 | 0 | 1 | 0 |

## Chạy lại

Notebook `03_eval_ood.ipynb` với `CONFIG = "sft_v3_1.yaml"`, `RUN_BASE = False`, gắn output của notebook
train v3.1 (trên Kaggle: `03d-eval-test-ood-sft-v3-1-vitinsql`). Chấm lại bằng `vitinsql regrade`
với `--db-root data/custom_dbs`: cùng 291.
