# SFT v2 (distillation) trên `test_ood`

Cùng bộ test với `test-ood-sft-v1.md`: 420 câu hỏi trên 210 câu SQL, 5 database tự tạo không có
trong dữ liệu train (391 câu do DeepSeek v4-pro diễn đạt lại, 29 câu dùng câu hỏi mẫu). Greedy,
không thinking, cùng prompt và cùng bộ chấm (bỏ qua thứ tự cột).

| Model | Đúng / 420 | EX |
| --- | --- | --- |
| **SFT v2 (distill)** | **270** | **64,3%** |
| SFT v1 | 210 | 50,0% |
| Qwen3.5-2B gốc | 160 | 38,1% |

So từng câu: 85 câu chỉ v2 đúng, 25 câu chỉ v1 đúng; so với model gốc: 135 và 25.
Theo 210 câu SQL (mỗi câu có 2 cách hỏi): v2 đúng cả hai ở 110, một trong hai ở 50, không cái nào
ở 50 (v1: 83, 44, 83).

Trên dev, v2 chỉ hơn v1 0,7 điểm (71,5% so với 70,8%); trên database mới hơn 14,3 điểm. Khoảng
cách giữa dev và test_ood giảm từ 20,8 điểm (v1) xuống 7,2 điểm: đáp án của thầy giúp model khái
quát sang database lạ tốt hơn hẳn.

## Theo nguồn câu hỏi

| Nguồn | n | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- |
| DeepSeek v4-pro diễn đạt lại | 391 | 65,0% | 50,6% | 39,4% |
| Câu hỏi mẫu | 29 | 55,2% | 41,4% | 20,7% |

v2 tăng ở cả hai nhóm (+14,4 và +13,8 điểm), nên mức tăng không đến từ việc v2 quen văn phong của
DeepSeek (thầy chỉ viết SQL cho câu hỏi train, không viết câu hỏi).

## Theo database

| Database | n | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- |
| quan_an | 82 | 78,0% | 67,1% | 36,6% |
| ban_hang | 72 | 77,8% | 61,1% | 40,3% |
| truong_hoc | 104 | 64,4% | 46,2% | 48,1% |
| nhan_su | 70 | 54,3% | 42,9% | 37,1% |
| thu_vien | 92 | 48,9% | 35,9% | 27,2% |

## Theo lớp SQL

| Lớp | n | v2 | v1 | Gốc |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 85,7% | 76,8% | 67,9% |
| SELECT_WHERE | 62 | 80,6% | 61,3% | 45,2% |
| SIMPLE | 24 | 79,2% | 66,7% | 45,8% |
| GROUP_BY | 30 | 70,0% | 70,0% | 30,0% |
| ORDER_LIMIT | 30 | 70,0% | 63,3% | 23,3% |
| JOIN | 82 | **65,9%** | 34,1% | 51,2% |
| GROUP_HAVING | 30 | 63,3% | 40,0% | 13,3% |
| NESTED | 28 | 53,6% | 42,9% | 17,9% |
| SET_OP | 42 | 38,1% | 31,0% | 26,2% |
| JOIN_ORDER | 36 | 19,4% | 22,2% | 13,9% |

JOIN, lớp duy nhất mà v1 thua model gốc, giờ tăng gấp gần đôi (34,1% lên 65,9%). JOIN_ORDER vẫn
là lớp yếu nhất.

## Loại lỗi (150 câu sai, v1: 210)

| Loại | v2 | v1 |
| --- | --- | --- |
| wrong_result | 92 | 108 |
| no_such_column | 35 | 74 |
| empty_output | 22 | 24 |
| other_error | 1 | 3 |
| no_such_table | 0 | 1 |

Lỗi sai tên cột giảm một nửa (74 xuống 35).

## Chạy lại

Notebook `03_eval_ood.ipynb` với `CONFIG = "sft_v2.yaml"`, `RUN_BASE = False`, gắn output của
notebook train v2 (trên Kaggle: `03b-eval-test-ood-sft-v2-vitinsql`, 553 giây). Chấm lại:
`uv run vitinsql regrade --report <report.json> --db-root data/custom_dbs` (cùng 270).
