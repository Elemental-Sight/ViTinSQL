# SFT v2.1: như SFT v2, nhưng giữ lại INTERSECT trong đáp án

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng mã đánh giá và cùng bộ chấm với
v1 và v2. Train từ model gốc, cùng cấu hình với v2 (`configs/sft_v2_1.yaml`). Dữ liệu chỉ khác v2
ở 98 câu mà thầy đã bỏ INTERSECT: 80 câu được thầy viết lại có INTERSECT, 18 câu dùng SQL gold.

**EX = 718 / 985 = 72,9%** (SFT v2: 704 = 71,5%; SFT v1: 697 = 70,8%; baseline: 492 = 49,9%).

So từng câu với v2: 33 câu chỉ v2.1 đúng, 19 câu chỉ v2 đúng (kiểm định dấu hai phía p = 0,07).
So với v1: 95 và 74 (p = 0,12).

## INTERSECT đã trở lại

34 câu dev có INTERSECT trong gold:

| Model | Câu trả lời có dùng INTERSECT | Đúng |
| --- | --- | --- |
| SFT v2.1 | 27 | 21 |
| SFT v2 | 1 | 13 |
| SFT v1 | 30 | 23 |

## Theo lớp SQL

| Lớp | n | v2.1 | v2 | v1 |
| --- | --- | --- | --- | --- |
| SELECT_WHERE | 105 | 89,5% | 88,6% | 83,8% |
| AGG_ONLY | 176 | 88,6% | 88,6% | 88,6% |
| ORDER_LIMIT | 95 | 88,4% | 87,4% | 85,3% |
| SIMPLE | 37 | 83,8% | 89,2% | 73,0% |
| GROUP_BY | 186 | 67,2% | 67,2% | 69,4% |
| GROUP_HAVING | 63 | 66,7% | 66,7% | 58,7% |
| JOIN | 142 | 65,5% | 64,8% | 59,2% |
| NESTED | 79 | 55,7% | 51,9% | 50,6% |
| JOIN_ORDER | 31 | 48,4% | 38,7% | 54,8% |
| SET_OP | 71 | **47,9%** | 38,0% | 53,5% |

## Loại lỗi (267 câu sai, v2: 281)

| Loại | v2.1 | v2 | v1 |
| --- | --- | --- | --- |
| wrong_result | 168 | 178 | 172 |
| no_such_column | 62 | 66 | 78 |
| empty_output | 23 | 26 | 29 |
| no_such_table | 7 | 5 | 1 |
| syntax_error | 4 | 3 | 4 |
| other_error | 2 | 2 | 4 |
| timeout | 1 | 1 | 0 |

## Điều cần nhớ khi đọc

- Phần tăng rõ nguyên nhân là INTERSECT (+8 câu trong tổng +14). Các chênh lệch nhỏ ở lớp khác có
  thể chỉ là dao động giữa hai lần train.
- SET_OP vẫn thấp hơn v1 (34 so với 38 câu trên 71).
- Một lần chạy duy nhất, chưa lặp với seed khác.

## Huấn luyện

Từ log của notebook Kaggle `02c-sft-v2-1-distill-vitinsql` (T4, cùng docker image với v2):

- 4.819 mẫu (bỏ 252 mẫu dài hơn 3072 token), 2 epoch, 604 bước.
- `train_runtime` 11.967,6 giây (khoảng 3,3 giờ), `train_loss` trung bình 0,106.
- Bộ nhớ GPU cao nhất: 14,4 GB (v2: 9,9 GB; cùng cấu hình, chưa rõ vì sao khác).
- Adapter nằm trong output của notebook Kaggle (`outputs/vitinsql-2b-sft-v2.1`).

## Chạy lại

1. Tạo dữ liệu: các lệnh `data distill --redo-from` và `data build-distill` của v2.1 trong
   `docs/devlog.md`, ra file `data/processed/train_distill_v2_1.jsonl`.
2. Đóng gói và tải dữ liệu lên Kaggle (`scripts/pack_kaggle_data.py`).
3. Notebook `02_sft.ipynb` với `CONFIG = "sft_v2_1.yaml"`, `SMOKE = False`.
4. `uv run vitinsql regrade --report <report.json> --db-root data/spider/spider_data/database`
   (cùng 718).
