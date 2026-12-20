# Kết quả đánh giá

Nơi lưu kết quả đo thật sau mỗi lần chạy (baseline, SFT, GRPO, distill). Chỉ lưu thứ nhỏ và cần
giữ lại. Mọi con số đều đến từ một lần chạy thật, không điền số ước chừng.

## Mỗi lần chạy gồm

| File | Nội dung |
| --- | --- |
| `<tên-lần-chạy>.json` | Báo cáo đầy đủ từ `EvalReport.save_json` (từng câu: SQL dự đoán, SQL chuẩn, đúng/sai, loại lỗi). |
| `<tên-lần-chạy>.md` | Bản tóm tắt: EX tổng, EX theo lớp SQL, các loại lỗi, kèm cách chạy lại. |

Tên gợi ý: `baseline-qwen3.5-2b`, `sft-v1` cho `dev_in_domain` (985 câu); thêm tiền tố
`test-ood-` cho `test_ood` (420 câu trên 5 database tự tạo), ví dụ `test-ood-sft-v1`.

## Cách lấy kết quả

1. Chạy notebook trên Kaggle (`notebooks/01_baseline.ipynb`, `notebooks/02_sft.ipynb`).
2. Tải `baseline_report.json` hoặc `sft_report.json` từ phần Output của notebook.
3. Đổi tên, bỏ vào thư mục này, rồi ghi vài dòng số chính vào `docs/devlog.md`.

## Không commit vào đây

Checkpoint, adapter và dữ liệu lớn. Adapter đẩy lên Hugging Face, chỉ ghi liên kết vào devlog.
