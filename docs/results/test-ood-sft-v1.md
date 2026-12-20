# SFT v1 và Qwen3.5-2B gốc trên `test_ood`

`test_ood` gồm 420 câu hỏi tiếng Việt trên 210 câu SQL viết tay, chạy trên 5 database tự tạo
(`ban_hang`, `quan_an`, `nhan_su`, `truong_hoc`, `thu_vien`). Các database này không có trong dữ
liệu train. Cách đo giống dev: greedy, không thinking, cùng prompt và cùng bộ chấm.

| Model | Đúng / 420 | EX |
| --- | --- | --- |
| SFT v1 | 190 | **45,2%** |
| Qwen3.5-2B gốc | 158 | 37,6% |

So từng câu: 88 câu chỉ SFT đúng, 56 câu chỉ model gốc đúng.
Theo 210 câu SQL (mỗi câu có 2 cách hỏi): SFT đúng cả hai ở 73, một trong hai ở 44, không cái nào
ở 93. Model gốc lần lượt là 52, 54, 104.

So với dev (SFT 68,1%, model gốc 47,1%): sang database mới SFT giảm 23 điểm, khoảng cách với model
gốc thu hẹp từ 21 xuống 7,6 điểm.

## Theo database

| Database | n | SFT | Gốc |
| --- | --- | --- | --- |
| quan_an | 82 | 62,2% | 37,8% |
| ban_hang | 72 | 52,8% | 40,3% |
| truong_hoc | 104 | 42,3% | 47,1% |
| nhan_su | 70 | 38,6% | 34,3% |
| thu_vien | 92 | 32,6% | 27,2% |

## Theo lớp SQL

| Lớp | n | SFT | Gốc | Chênh |
| --- | --- | --- | --- | --- |
| AGG_ONLY | 56 | 75,0% | 64,3% | +10,7 |
| SIMPLE | 24 | 66,7% | 45,8% | +20,8 |
| SELECT_WHERE | 62 | 61,3% | 45,2% | +16,1 |
| ORDER_LIMIT | 30 | 56,7% | 26,7% | +30,0 |
| GROUP_HAVING | 30 | 40,0% | 13,3% | +26,7 |
| NESTED | 28 | 39,3% | 17,9% | +21,4 |
| JOIN | 82 | 32,9% | 51,2% | **-18,3** |
| SET_OP | 42 | 31,0% | 26,2% | +4,8 |
| JOIN_ORDER | 36 | 22,2% | 11,1% | +11,1 |
| GROUP_BY | 30 | 20,0% | 30,0% | **-10,0** |

## Loại lỗi

| Loại | SFT | Gốc |
| --- | --- | --- |
| wrong_result | 130 | 143 |
| no_such_column | 71 | 79 |
| empty_output | 26 | 34 |
| other_error | 2 | 3 |
| syntax_error | 0 | 3 |
| no_such_table | 1 | 0 |

## SFT học thói quen của Spider

Đọc các câu model gốc đúng mà SFT sai (JOIN, GROUP_BY):

- **Thứ tự cột.** SFT viết `SELECT COUNT(*), thanh_pho ... GROUP BY thanh_pho` (kiểu Spider), trong
  khi câu hỏi và SQL chuẩn để cột nhóm trước. Bộ chấm so cả thứ tự cột, nên bị tính sai. Có 21 câu
  SFT sai chỉ vì thứ tự cột (model gốc: 2). Nếu không xét thứ tự cột, SFT đạt 211/420 = 50,2%. Con
  số chính vẫn là 45,2%, vì bộ chấm không đổi giữa các lần đo.
- **Thiếu DISTINCT** khi JOIN qua bảng chi tiết, nên kết quả bị lặp dòng: 5 câu (model gốc: 6).
- **Bí danh `T1`, `T2`** và chuỗi JOIN thừa, dẫn đến `no such column: T1.ho_ten`.
- **Ngày dd/mm/yyyy bị đọc thành mm/dd**: ví dụ "06/07/2025" thành `2025-06-07`.

Đây là việc cho các phase sau. GRPO thưởng theo kết quả chạy SQL trên nhiều kiểu database, còn
distill dạy theo SQL của DeepSeek, cả hai có thể giảm các thói quen này.

## Điều cần nhớ khi đọc

- 420 câu nhưng chỉ có 210 câu SQL khác nhau, và 2 cách hỏi của cùng một câu không độc lập. Sai số
  ngẫu nhiên khoảng ±6–7 điểm (95%). Chênh 7,6 điểm giữa SFT và model gốc chỉ vừa đủ để tin là có.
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
model gốc khoảng 430 giây. Báo cáo từng câu: `test-ood-sft-v1.json`, `test-ood-baseline-qwen3.5-2b.json`.
