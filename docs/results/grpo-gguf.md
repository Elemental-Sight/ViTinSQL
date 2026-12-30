# GRPO nén GGUF: 8-bit và 4-bit

Đo trên laptop (RTX 4050 6 GB, Windows) bằng `llama-server` của llama.cpp b13727, greedy, không
thinking, cùng prompt và cùng bộ chấm với các bản trước. Ngày 2026-12-27.

| Bản | Dung lượng | dev (985) | `test_ood` (420) | Tốc độ viết |
| --- | --- | --- | --- | --- |
| **Q8_0** (8-bit, bản chính) | 2,01 GB | **751 = 76,2%** | **297 = 70,7%** | khoảng 80 token/giây |
| Q4_K_M (4-bit) | 1,29 GB | 720 = 73,1% | 280 = 66,7% | khoảng 116 token/giây |
| Chưa nén, đo trên Kaggle | | 752 = 76,3% | 294 = 70,0% | |

Tốc độ đo khi hỏi từng câu một, trên ít mẫu, nên chỉ là mức ước lượng.

So từng câu, 4-bit với 8-bit: trên dev 25 câu chỉ 4-bit đúng, 56 câu chỉ 8-bit đúng (kiểm định dấu hai
phía p = 0,001); trên `test_ood` là 15 và 32 (p = 0,019). Quy tắc đặt trước khi đo: chỉ chọn 4-bit nếu
kém không quá khoảng 1 điểm. Nó kém 3 đến 4 điểm, nên bản chính là 8-bit.

## Theo lớp SQL (số câu đúng)

| Nhóm | dev: n | 8-bit | 4-bit | ood: n | 8-bit | 4-bit |
| --- | --- | --- | --- | --- | --- | --- |
| SIMPLE | 37 | 31 | 29 | 24 | 20 | 21 |
| SELECT_WHERE | 105 | 97 | 97 | 62 | 51 | 51 |
| AGG_ONLY | 176 | 162 | 158 | 56 | 49 | 47 |
| ORDER_LIMIT | 95 | 88 | 83 | 30 | 23 | 23 |
| GROUP_BY | 186 | 130 | 126 | 30 | 20 | 20 |
| GROUP_HAVING | 63 | 46 | 47 | 30 | 22 | 19 |
| JOIN | 142 | 97 | 91 | 82 | 61 | 53 |
| JOIN_ORDER | 31 | 16 | 10 | 36 | 12 | 9 |
| NESTED | 79 | 41 | 42 | 28 | 19 | 20 |
| SET_OP | 71 | 43 | 37 | 42 | 20 | 17 |

## Chạy lại

```bash
uv run python scripts/eval_gguf.py --server path/to/llama-server --gguf vitinsql-2b-grpo-Q8_0.gguf \
    --data data/processed/test_ood.jsonl --db-root data/custom_dbs --out report.json
```

Với dev: `--data data/processed/dev_in_domain.jsonl --db-root data/spider/spider_data/database`.
Báo cáo từng câu: `grpo-q8-0.json`, `grpo-q4-k-m.json` và hai file `test-ood-` tương ứng.
