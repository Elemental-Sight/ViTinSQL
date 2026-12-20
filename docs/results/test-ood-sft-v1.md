# SFT v1 và Qwen3.5-2B gốc trên `test_ood`

`test_ood` gồm 420 câu hỏi tiếng Việt trên 210 câu SQL viết tay, chạy trên 5 database tự tạo
(`ban_hang`, `quan_an`, `nhan_su`, `truong_hoc`, `thu_vien`). Các database này không có trong dữ
liệu train. Cách đo giống dev: greedy, không thinking, cùng prompt và cùng bộ chấm (bỏ qua thứ tự
cột, giống bộ chấm chính thức của Spider).

| Model | Đúng / 420 | EX |
| --- | --- | --- |
| SFT v1 | 210 | **50,0%** |
| Qwen3.5-2B gốc | 160 | 38,1% |

So từng câu: 103 câu chỉ SFT đúng, 53 câu chỉ model gốc đúng.
Theo 210 câu SQL (mỗi câu có 2 cách hỏi): SFT đúng cả hai ở 83, một trong hai ở 44, không cái nào
ở 83. Model gốc lần lượt là 54, 52, 104.

So với dev (SFT 70,8%, model gốc 49,9%): sang database mới SFT giảm 20,8 điểm, khoảng cách với
model gốc thu hẹp từ 20,9 xuống 11,9 điểm.

## Phiên bản bộ test

Đây là bộ test sau hai lần duyệt: 391 câu do DeepSeek v4-pro diễn đạt lại và 29 câu dùng câu hỏi
mẫu. Lần duyệt thứ hai dựa trên kiểm tra độc lập bằng OpenAI gpt-6-luna, đưa thêm 9 câu về câu hỏi
mẫu (xem `configs/test_ood_review.yaml` và `docs/devlog.md`). Trên 411 câu không đổi, kết quả của
cả hai model giống hệt lần chạy trước, nên cách đo ổn định.

Các số cũ, để đối chiếu:

| Lần đo | Bộ test | Bộ chấm | SFT v1 | Model gốc |
| --- | --- | --- | --- | --- |
| Kaggle v2 | 20 câu mẫu | so cả thứ tự cột | 190 (45,2%) | 158 (37,6%) |
| chấm lại v2 | 20 câu mẫu | bỏ qua thứ tự cột | 211 (50,2%) | 160 (38,1%) |
| **Kaggle v3** | **29 câu mẫu** | **bỏ qua thứ tự cột** | **210 (50,0%)** | **160 (38,1%)** |

## Theo database

| Database | n | SFT | Gốc | Chênh |
| --- | --- | --- | --- | --- |
| quan_an | 82 | 67,1% | 36,6% | +30,5 |
| ban_hang | 72 | 61,1% | 40,3% | +20,8 |
| truong_hoc | 104 | 46,2% | 48,1% | -1,9 |
| nhan_su | 70 | 42,9% | 37,1% | +5,7 |
| thu_vien | 92 | 35,9% | 27,2% | +8,7 |

## Theo lớp SQL

| Lớp | n | SFT | Gốc | Chênh |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 76,8% | 67,9% | +8,9 |
| GROUP_BY | 30 | 70,0% | 30,0% | +40,0 |
| SIMPLE | 24 | 66,7% | 45,8% | +20,8 |
| ORDER_LIMIT | 30 | 63,3% | 23,3% | +40,0 |
| SELECT_WHERE | 62 | 61,3% | 45,2% | +16,1 |
| NESTED | 28 | 42,9% | 17,9% | +25,0 |
| GROUP_HAVING | 30 | 40,0% | 13,3% | +26,7 |
| JOIN | 82 | 34,1% | 51,2% | **-17,1** |
| SET_OP | 42 | 31,0% | 26,2% | +4,8 |
| JOIN_ORDER | 36 | 22,2% | 13,9% | +8,3 |

## Loại lỗi

| Loại | SFT | Gốc |
| --- | --- | --- |
| wrong_result | 108 | 140 |
| no_such_column | 74 | 81 |
| empty_output | 24 | 34 |
| other_error | 3 | 3 |
| syntax_error | 0 | 2 |
| no_such_table | 1 | 0 |

## SFT học thói quen của Spider

JOIN là lớp duy nhất SFT thua rõ model gốc. Đọc các câu model gốc đúng mà SFT sai:

- **Thiếu DISTINCT** khi JOIN qua bảng chi tiết, nên kết quả bị lặp dòng.
- **Bí danh `T1`, `T2`** và chuỗi JOIN thừa, dẫn đến `no such column: T1.ho_ten`.
- **Đoán giá trị thay vì JOIN**: `WHERE ma_danh_muc = 3` thay vì JOIN sang `danh_muc` theo tên.
- **Ngày dd/mm/yyyy bị đọc thành mm/dd**: ví dụ "06/07/2025" thành `2025-06-07`.

Trước khi bỏ qua thứ tự cột, SFT còn bị tính sai 21 câu chỉ vì viết `SELECT COUNT(*), thanh_pho`
thay vì `SELECT thanh_pho, COUNT(*)` (cũng là thói quen của Spider).

Distill (dạy theo SQL của DeepSeek, chỉ giữ SQL chạy ra đúng kết quả) và GRPO (thưởng theo kết quả
chạy SQL) là hai bước tiếp theo nhắm vào các thói quen này.

## Điều cần nhớ khi đọc

- 420 câu nhưng chỉ có 210 câu SQL khác nhau, và 2 cách hỏi của cùng một câu không độc lập. Sai số
  ngẫu nhiên khoảng ±6–7 điểm (95%).
- Một lần chạy duy nhất cho mỗi phiên bản bộ test, không lặp với seed khác.

## Sửa lỗi trước khi đo

Lần chạy đầu (Kaggle v1) cho SFT 8,8% vì model không dừng: cấu hình Qwen3.5 lấy `<|endoftext|>`
làm điểm dừng, còn SFT kết thúc câu trả lời bằng `<|im_end|>`. Khi nạp lại adapter từ file, model
viết tiếp các lượt hội thoại tưởng tượng đến hết 256 token, và bước lấy SQL lấy nhầm khối cuối đã
bị cắt. Kiểm tra trên 100 câu dev đầu: chấm ngay sau train (notebook 02) đúng 63, nạp lại từ file
đúng 15. `make_hf_generate` nay dừng ở cả hai token. Model gốc không bị ảnh hưởng, và các số trên
dev không bị ảnh hưởng (không có câu nào lỗi `format_error`).

## Cách chạy lại

Kaggle notebook `duongduy007/03-eval-test-ood-vitinsql` **phiên bản 3** (riêng tư, sẽ công khai khi
phát hành), từ `notebooks/03_eval_ood.ipynb` với code nhánh `feat/custom-dbs`. Gắn dataset riêng
tư `vitinsql-test-ood` (phiên bản 2) và output của notebook 02 (adapter `outputs/vitinsql-2b-sft`).
Cả notebook chạy 1.039 giây: nạp model 152 giây, SFT 450 giây, model gốc 427 giây. Chấm lại trên
máy: `uv run vitinsql regrade --report docs/results/test-ood-sft-v1.json --db-root data/custom_dbs`
(ra đúng 210/420). Báo cáo từng câu: `test-ood-sft-v1.json`, `test-ood-baseline-qwen3.5-2b.json`.
