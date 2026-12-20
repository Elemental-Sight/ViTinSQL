# SFT v1 và Qwen3.5-2B gốc trên `test_ood`

`test_ood` gồm 420 câu hỏi tiếng Việt trên 210 câu SQL viết tay, chạy trên 5 database tự tạo
(`ban_hang`, `quan_an`, `nhan_su`, `truong_hoc`, `thu_vien`). Các database này không có trong dữ
liệu train. Cách đo giống dev: greedy, không thinking, cùng prompt và cùng bộ chấm (bỏ qua thứ tự
cột, giống bộ chấm chính thức của Spider).

| Model | Đúng / 420 | EX |
| --- | --- | --- |
| SFT v1 | 211 | **50,2%** |
| Qwen3.5-2B gốc | 160 | 38,1% |

So từng câu: 102 câu chỉ SFT đúng, 51 câu chỉ model gốc đúng.
Theo 210 câu SQL (mỗi câu có 2 cách hỏi): SFT đúng cả hai ở 83, một trong hai ở 45, không cái nào
ở 82. Model gốc lần lượt là 53, 54, 103.

So với dev (SFT 70,8%, model gốc 49,9%): sang database mới SFT giảm 20,6 điểm, khoảng cách với
model gốc thu hẹp từ 20,9 xuống 12,1 điểm.

Lúc đo, bộ chấm còn so cả thứ tự cột và cho SFT 190/420 = 45,2%, model gốc 158/420 = 37,6%. 21 câu
SFT bị tính sai chỉ vì viết `SELECT COUNT(*), thanh_pho` thay vì `SELECT thanh_pho, COUNT(*)` (thói
quen của Spider); model gốc có 2 câu như vậy. Sau đó bộ chấm đổi sang bỏ qua thứ tự cột và cả bốn
báo cáo (dev, test_ood, SFT, model gốc) được chấm lại bằng `vitinsql regrade`.

## Theo database

| Database | n | SFT | Gốc |
| --- | --- | --- | --- |
| quan_an | 82 | 65,9% | 37,8% |
| ban_hang | 72 | 61,1% | 40,3% |
| truong_hoc | 104 | 47,1% | 47,1% |
| nhan_su | 70 | 42,9% | 37,1% |
| thu_vien | 92 | 37,0% | 27,2% |

## Theo lớp SQL

| Lớp | n | SFT | Gốc | Chênh |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 76,8% | 67,9% | +8,9 |
| GROUP_BY | 30 | 73,3% | 30,0% | +43,3 |
| SIMPLE | 24 | 66,7% | 45,8% | +20,8 |
| ORDER_LIMIT | 30 | 63,3% | 26,7% | +36,7 |
| SELECT_WHERE | 62 | 61,3% | 45,2% | +16,1 |
| GROUP_HAVING | 30 | 40,0% | 13,3% | +26,7 |
| NESTED | 28 | 39,3% | 17,9% | +21,4 |
| JOIN | 82 | 35,4% | 51,2% | **-15,9** |
| SET_OP | 42 | 31,0% | 26,2% | +4,8 |
| JOIN_ORDER | 36 | 22,2% | 11,1% | +11,1 |

## Loại lỗi

| Loại | SFT | Gốc |
| --- | --- | --- |
| wrong_result | 109 | 141 |
| no_such_column | 71 | 79 |
| empty_output | 26 | 34 |
| other_error | 2 | 3 |
| syntax_error | 0 | 3 |
| no_such_table | 1 | 0 |

## SFT học thói quen của Spider

Đọc các câu model gốc đúng mà SFT sai, nhất là JOIN (lớp duy nhất SFT thua rõ):

- **Thiếu DISTINCT** khi JOIN qua bảng chi tiết, nên kết quả bị lặp dòng: 5 câu (model gốc: 6).
- **Bí danh `T1`, `T2`** và chuỗi JOIN thừa, dẫn đến `no such column: T1.ho_ten`.
- **Đoán giá trị thay vì JOIN**: `WHERE ma_danh_muc = 3` thay vì JOIN sang `danh_muc` theo tên.
- **Ngày dd/mm/yyyy bị đọc thành mm/dd**: ví dụ "06/07/2025" thành `2025-06-07`.

Đây là việc cho các phase sau. GRPO thưởng theo kết quả chạy SQL trên nhiều kiểu database, còn
distill dạy theo SQL của DeepSeek, cả hai có thể giảm các thói quen này.

## Điều cần nhớ khi đọc

- 420 câu nhưng chỉ có 210 câu SQL khác nhau, và 2 cách hỏi của cùng một câu không độc lập. Sai số
  ngẫu nhiên khoảng ±6–7 điểm (95%).
- Một lần chạy duy nhất, không lặp với seed khác.
- 400 câu do DeepSeek v4-pro diễn đạt lại, 20 câu dùng câu hỏi mẫu. Chủ dự án đã duyệt các câu bị
  gắn cờ.

## Sửa lỗi trước khi đo

Lần chạy đầu cho SFT 8,8% vì model không dừng: cấu hình Qwen3.5 lấy `<|endoftext|>` làm điểm dừng,
còn SFT kết thúc câu trả lời bằng `<|im_end|>`. Khi nạp lại adapter từ file, model viết tiếp các
lượt hội thoại tưởng tượng đến hết 256 token, và bước lấy SQL lấy nhầm khối cuối đã bị cắt. Kiểm
tra trên 100 câu dev đầu: chấm ngay sau train (notebook 02) đúng 63, nạp lại từ file đúng 15.
`make_hf_generate` nay dừng ở cả hai token. Model gốc không bị ảnh hưởng (158/420 ở cả hai lần), và
các số trên dev không bị ảnh hưởng (không có câu nào lỗi `format_error`).

## Cách chạy lại

`notebooks/03_eval_ood.ipynb` trên Kaggle (T4), gắn dataset riêng tư `vitinsql-test-ood` và output
của notebook 02 (adapter `outputs/vitinsql-2b-sft`). Lần chạy này dùng code nhánh `feat/custom-dbs`
(commit `bf297de`). Cả notebook chạy khoảng 1.040 giây: nạp model 150 giây, SFT khoảng 450 giây,
model gốc khoảng 430 giây. Chấm lại: `uv run vitinsql regrade --report
docs/results/test-ood-sft-v1.json --db-root data/custom_dbs`. Báo cáo từng câu:
`test-ood-sft-v1.json`, `test-ood-baseline-qwen3.5-2b.json`.
