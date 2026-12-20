# SFT v1: Qwen3.5-2B + LoRA (r=16) trên ViSpider train đã làm sạch

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng mã đánh giá với baseline.

**EX = 671 / 985 = 68,1%** (baseline chưa huấn luyện: 464 / 985 = 47,1%, tăng 21,0 điểm).

So từng câu với baseline: 264 câu sai thành đúng, 57 câu đúng thành sai.

## Theo lớp SQL

| Lớp | SFT đúng/tổng | SFT | Baseline | Chênh |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 156 / 176 | 88,6% | 70,5% | +18,2 |
| ORDER_LIMIT | 79 / 95 | 83,2% | 46,3% | +36,8 |
| SELECT_WHERE | 84 / 105 | 80,0% | 60,0% | +20,0 |
| SIMPLE | 25 / 37 | 67,6% | 43,2% | +24,3 |
| GROUP_BY | 116 / 186 | 62,4% | 34,9% | +27,4 |
| JOIN | 82 / 142 | 57,7% | 50,7% | +7,0 |
| GROUP_HAVING | 35 / 63 | 55,6% | 46,0% | +9,5 |
| JOIN_ORDER | 17 / 31 | 54,8% | 25,8% | +29,0 |
| SET_OP | 37 / 71 | 52,1% | 18,3% | +33,8 |
| NESTED | 40 / 79 | 50,6% | 38,0% | +12,7 |

## Loại lỗi (314 câu sai, baseline: 521)

| Loại | SFT | Baseline |
| --- | --- | --- |
| wrong_result | 198 | 309 |
| no_such_column | 78 | 125 |
| empty_output | 29 | 51 |
| other_error | 4 | 12 |
| syntax_error | 4 | 5 |
| no_such_table | 1 | 19 |

## Theo database

Thấp nhất: `pets_1` 15/40 (38%, **giảm** so với baseline 48%), `world_1` 50/116 (43%), `car_1` 41/92 (45%).
Cao nhất: `poker_player` 39/40 (98%), `singer` 27/30 (90%), `orchestra` 32/36 (89%).

## Điều cần nhớ khi đọc

- Tập đánh giá là các database Spider dev, còn câu hỏi đi theo cặp diễn đạt lại, nên sai số do ngẫu nhiên không nhỏ.
- Đây là một lần chạy duy nhất, chưa có lần lặp với seed khác.
- Chưa đo trên `test_ood` (database tự tạo, chưa có câu hỏi).

## Huấn luyện

Lấy từ log của notebook trên Kaggle (T4):

- 4.819 mẫu (sau khi bỏ mẫu dài hơn 3072 token), 2 epoch, 604 bước.
- `train_runtime` 13.962,5 giây (khoảng 3,9 giờ), 0,69 mẫu/giây.
- `train_loss` trung bình 0,110; loss ở bước 10 là 0,548, ở bước 600 là 0,054.
- Bộ nhớ GPU cao nhất: 9,9 GB.
- Adapter LoRA được đẩy lên Hugging Face (`Saved model to .../vitinsql-2b-sft-v1` trong log).

## Cách chạy lại

`notebooks/02_sft.ipynb` trên Kaggle (T4) với `SMOKE = False`, cấu hình `configs/sft.yaml`
(LoRA r=16 trên q/k/v/o/gate/up/down, 2 epoch, `max_seq_length` 3072). Cả notebook chạy
14.943,5 giây (cài đặt, huấn luyện, đánh giá, lưu adapter). Báo cáo từng câu: `sft-v1.json`.
