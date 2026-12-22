# SFT v2: Qwen3.5-2B + LoRA (r=16), đáp án do DeepSeek flash viết lại (distillation)

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng mã đánh giá và cùng bộ chấm với
SFT v1 (bỏ qua thứ tự cột). Train từ model gốc, cùng cấu hình với v1 (`configs/sft_v2.yaml`), chỉ
khác đáp án: 4.177 / 5.071 câu dùng SQL của thầy (kết quả khớp gold), 894 câu giữ SQL gold.

**EX = 704 / 985 = 71,5%** (SFT v1: 697 / 985 = 70,8%; baseline: 492 / 985 = 49,9%).

So từng câu với v1: 95 câu chỉ v2 đúng, 88 câu chỉ v1 đúng. Trên dev, v1 và v2 gần như ngang nhau.

## Theo lớp SQL

| Lớp | n | v2 | v1 | Chênh |
| --- | --- | --- | --- | --- |
| SIMPLE | 37 | 89,2% | 73,0% | +16,2 |
| AGG_ONLY | 176 | 88,6% | 88,6% | 0,0 |
| SELECT_WHERE | 105 | 88,6% | 83,8% | +4,8 |
| ORDER_LIMIT | 95 | 87,4% | 85,3% | +2,1 |
| GROUP_BY | 186 | 67,2% | 69,4% | -2,2 |
| GROUP_HAVING | 63 | 66,7% | 58,7% | +8,0 |
| JOIN | 142 | 64,8% | 59,2% | +5,6 |
| NESTED | 79 | 51,9% | 50,6% | +1,3 |
| JOIN_ORDER | 31 | 38,7% | 54,8% | **-16,1** |
| SET_OP | 71 | 38,0% | 53,5% | **-15,5** |

## Loại lỗi (281 câu sai, v1: 288)

| Loại | v2 | v1 |
| --- | --- | --- |
| wrong_result | 178 | 172 |
| no_such_column | 66 | 78 |
| empty_output | 26 | 29 |
| no_such_table | 5 | 1 |
| syntax_error | 3 | 4 |
| other_error | 2 | 4 |
| timeout | 1 | 0 |

## Điều cần nhớ khi đọc

- **SET_OP giảm vì dữ liệu của thầy.** Trong 333 câu train loại SET_OP, gold luôn dùng
  INTERSECT/UNION/EXCEPT; thầy viết lại 213 câu bằng IN, subquery hoặc GROUP BY. Các câu đó vẫn
  đúng kết quả trên database train nên qua bộ lọc, nhưng v2 học cách né set operation và viết sai
  trên câu mới (ví dụ ghép `Open_Year < 2009 AND Open_Year > 2011` thay vì INTERSECT).
- v2 ít thêm cột thừa hơn v1 (16 câu so với 24) và dùng DISTINCT nhiều hơn (153 câu so với 67).
- Dev là các database Spider với gold mang văn phong Spider, nên đáp án viết khác văn phong đó dễ
  bị chấm sai hơn. Kết quả trên database mới: `test-ood-sft-v2.md`.
- Một lần chạy duy nhất, chưa lặp với seed khác.

## Huấn luyện

Từ log của notebook Kaggle `02b-sft-v2-distill-vitinsql` (T4, cùng docker image với v1):

- 4.819 mẫu (bỏ 252 mẫu dài hơn 3072 token, giống v1), 2 epoch, 604 bước.
- `train_runtime` 12.750,3 giây (khoảng 3,5 giờ), 0,76 mẫu/giây.
- `train_loss` trung bình 0,107 (v1: 0,110).
- Bộ nhớ GPU cao nhất: 9,9 GB.
- Adapter nằm trong output của notebook Kaggle (`outputs/vitinsql-2b-sft-v2`), chưa đẩy lên
  Hugging Face.

## Chạy lại

1. `uv run vitinsql data distill --model flash --all` rồi
   `uv run vitinsql data build-distill --distill data/processed/distill_deepseek-flash.jsonl`.
2. Đóng gói và tải dữ liệu lên Kaggle (`scripts/pack_kaggle_data.py`).
3. Notebook `02_sft.ipynb` với `CONFIG = "sft_v2.yaml"`, `SMOKE = False`.
4. `uv run vitinsql regrade --report <report.json> --db-root data/spider/spider_data/database`.
