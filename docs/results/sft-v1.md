# SFT v1: Qwen3.5-2B + LoRA (r=16) trên ViSpider train đã làm sạch

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng mã đánh giá với baseline.

**EX = 697 / 985 = 70,8%** (baseline chưa huấn luyện: 492 / 985 = 49,9%, tăng 20,9 điểm).

Bộ chấm bỏ qua thứ tự cột (từ 20/12/2026, giống bộ chấm chính thức của Spider; chấm lại bằng
`vitinsql regrade`, không chạy lại model). Theo cách chấm cũ: SFT 671 / 985 = 68,1%, baseline
464 / 985 = 47,1%.

So từng câu với baseline: 264 câu chỉ SFT đúng, 59 câu chỉ baseline đúng.

## Theo lớp SQL

| Lớp | SFT đúng/tổng | SFT | Baseline | Chênh |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 156 / 176 | 88,6% | 72,2% | +16,5 |
| ORDER_LIMIT | 81 / 95 | 85,3% | 47,4% | +37,9 |
| SELECT_WHERE | 88 / 105 | 83,8% | 61,9% | +21,9 |
| SIMPLE | 27 / 37 | 73,0% | 43,2% | +29,7 |
| GROUP_BY | 129 / 186 | 69,4% | 46,2% | +23,1 |
| JOIN | 84 / 142 | 59,2% | 51,4% | +7,7 |
| GROUP_HAVING | 37 / 63 | 58,7% | 46,0% | +12,7 |
| JOIN_ORDER | 17 / 31 | 54,8% | 25,8% | +29,0 |
| SET_OP | 38 / 71 | 53,5% | 18,3% | +35,2 |
| NESTED | 40 / 79 | 50,6% | 38,0% | +12,7 |

## Loại lỗi (288 câu sai, baseline: 493)

| Loại | SFT | Baseline |
| --- | --- | --- |
| wrong_result | 172 | 281 |
| no_such_column | 78 | 124 |
| empty_output | 29 | 51 |
| other_error | 4 | 12 |
| syntax_error | 4 | 5 |
| no_such_table | 1 | 19 |
| timeout | 0 | 1 |

## Theo database

Thấp nhất: `pets_1` 16/40 (40%, **giảm** so với baseline 25/40 = 63%), `car_1` 41/92 (45%),
`world_1` 55/116 (47%).
Cao nhất: `concert_singer` 42/43 (98%), `poker_player` 39/40 (98%), `singer` 29/30 (97%).

## Điều cần nhớ khi đọc

- Tập đánh giá là các database Spider dev, còn câu hỏi đi theo cặp diễn đạt lại, nên sai số do ngẫu nhiên không nhỏ.
- Đây là một lần chạy duy nhất, chưa có lần lặp với seed khác.
- Kết quả trên database ngoài Spider: `test-ood-sft-v1.md`.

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
14.943,5 giây (cài đặt, huấn luyện, đánh giá, lưu adapter). Chấm lại báo cáo đã lưu:
`uv run vitinsql regrade --report docs/results/sft-v1.json --db-root data/spider/spider_data/database`.
Báo cáo từng câu: `sft-v1.json`.
