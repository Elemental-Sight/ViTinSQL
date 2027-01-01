<div align="center">

<img src="docs/images/logo.svg" width="72" alt="">

# ViTinSQL

### Hỏi database bằng tiếng Việt, nhận câu SQL và kết quả, không cần mạng.

Model ngôn ngữ nhỏ (2 tỷ tham số) chuyển câu hỏi tiếng Việt thành SQL,<br>
chạy ngay trên laptop có GPU 6 GB. Không tốn phí API, dữ liệu không rời khỏi máy.

<sub>Tên ghép từ <b>Vi</b>etnamese (tiếng Việt) + <b>Tin</b>y (nhỏ) + <b>SQL</b></sub>

[![CI](https://github.com/Elemental-Sight/ViTinSQL/actions/workflows/ci.yml/badge.svg)](https://github.com/Elemental-Sight/ViTinSQL/actions/workflows/ci.yml)
[![Giấy phép: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-0d6656)](LICENSE)
[![Model trên Hugging Face](https://img.shields.io/badge/model-Hugging%20Face-f0b429)](https://huggingface.co/Duy007/vitinsql-2b-gguf)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-566b65)

[English](README.md) | **Tiếng Việt**

[Chạy thử](#chạy-thử) · [Kết quả](#kết-quả) · [Cách làm](#cách-làm) · [Hạn chế](#hạn-chế)

<img src="docs/images/demo.gif" width="840" alt="Gõ câu hỏi tiếng Việt, nhận bảng kết quả kèm câu SQL, rồi mở sơ đồ các bảng đã dùng">

</div>

Câu hỏi trong đoạn trên là *Liệt kê tên và giá các sản phẩm thuộc danh mục Laptop*. Model tự nối hai
bảng để trả lời:

```sql
SELECT s.ten_san_pham, s.gia
FROM san_pham s
JOIN danh_muc d ON s.ma_danh_muc = d.ma_danh_muc
WHERE d.ten_danh_muc = 'Laptop'
```

Quay ngay trên laptop với thời gian chờ thật, khoảng một giây.

## Có gì trong này

- **Câu trả lời kiểm tra được.** Kết quả nào cũng kèm câu SQL, giá trị lấy từ câu hỏi được tô màu.
- **Sơ đồ dữ liệu.** Xem các bảng nối với nhau thế nào và câu hỏi vừa rồi dùng bảng nào.
- **Dùng với dữ liệu của bạn.** Chỉ tới thư mục chứa file SQLite. File chỉ được mở để đọc.
- **Toàn bộ cách làm.** Code tạo dữ liệu, notebook train, báo cáo từng câu và cả những thứ đã thử mà
  không hiệu quả.

## Kết quả

<div align="center">
<img src="docs/images/results-vi.svg" width="780" alt="Tỷ lệ đúng trên database chưa từng thấy tăng từ 38,1% trước khi train lên 70,7% ở bản 8-bit cuối cùng">
</div>

Một câu được tính là đúng khi SQL của model cho ra cùng kết quả với SQL mẫu. Chênh nhau một, hai điểm
thì chưa nói lên điều gì. Mỗi vòng thay đổi những gì được kể ở [trang riêng](docs/training-story.vi.md).

<details>
<summary>Toàn bộ số liệu, gồm cả các database Spider</summary>

| Model | Database tiếng Việt chưa từng thấy (420 câu) | Database Spider (985 câu) |
| --- | --- | --- |
| Trước khi train (Qwen3.5-2B) | 38,1% | 49,9% |
| Vòng 1: dữ liệu có sẵn (SFT v1) | 50,0% | 70,8% |
| Vòng 2: đáp án chưng cất (SFT v2) | 64,3% | 71,5% |
| Vòng 3: sửa lỗi `INTERSECT` (SFT v2.1) | 66,4% | 72,9% |
| Vòng 4: thêm câu nối bảng (SFT v3.1) | 69,3% | 74,8% |
| Vòng 5: học tăng cường (GRPO) | 70,0% | 76,3% |
| **Bản cuối: 8-bit, 2 GB, trên laptop** | **70,7%** | **76,2%** |
| Bản 4-bit, 1,3 GB, trên laptop | 66,7% | 73,1% |

Đây là bộ đề và cách chấm của riêng dự án (không xét thứ tự cột), nên đừng so với điểm Spider đã công
bố. Báo cáo từng câu nằm trong [docs/results/](docs/results/).

</details>

## Chạy thử

**1. Tải ba thứ:**

- [uv](https://docs.astral.sh/uv/), công cụ cài Python và thư viện
- [llama.cpp b13727](https://github.com/ggml-org/llama.cpp/releases/tag/b13727), chương trình chạy model.
  Với Windows và GPU NVIDIA, tải `llama-b13727-bin-win-cuda-12.4-x64.zip` và
  `cudart-llama-bin-win-cuda-12.4-x64.zip` rồi giải nén vào cùng một thư mục. Máy khác thì chọn file hợp
  với hệ điều hành (chưa thử)
- `vitinsql-2b-grpo-Q8_0.gguf` từ [Hugging Face](https://huggingface.co/Duy007/vitinsql-2b-gguf), nặng
  khoảng 2 GB

**2. Cài đặt và tạo năm database mẫu:**

```bash
git clone https://github.com/Elemental-Sight/ViTinSQL
cd ViTinSQL
uv sync
uv run vitinsql data custom-dbs
```

**3. Mở trang chat** (thay hai đường dẫn bằng nơi bạn lưu file, trên Windows là
`llama-server.exe`):

```bash
uv run vitinsql demo --llama-server path/to/llama-server --gguf path/to/vitinsql-2b-grpo-Q8_0.gguf
```

Trình duyệt sẽ tự mở. Muốn tắt, nhấn Ctrl + C trong cửa sổ lệnh. Hai tùy chọn hay dùng:

- `--db-root thu/muc/chua/file/sqlite` để hỏi trên dữ liệu của bạn
- `--gpu-layers 0` để chạy không cần GPU (chậm hơn, chưa đo)

## Cách làm

Qwen3.5-2B được fine-tune trên dữ liệu chưng cất từ DeepSeek, rồi học tăng cường (GRPO) và nén xuống 8-bit.
Quá trình này gồm năm vòng đọc câu sai và sửa nguyên nhân. Ba điều đáng kể nhất:

- **Dữ liệu có sẵn dạy cả thói quen xấu.** Sau vòng 1, câu nối bảng *tệ hơn* cả khi chưa train (từ 51%
  xuống 34%). Giữ câu hỏi nhưng để DeepSeek viết lại đáp án đưa nhóm này lên 66%.
- **Thầy cũng có điểm mù.** DeepSeek hay tránh `INTERSECT` nên model cũng tránh theo. Sửa 98 trong 5.071 đáp
  án đưa nhóm câu này từ 2 lên 11 câu đúng trên 20.
- **Học tăng cường chỉ giúp thêm một chút.** Model học trên 1.064 câu mà nó lúc đúng lúc sai, thêm được 3 câu
  đúng trên database mới và 15 câu trên Spider.

**[Đọc toàn bộ quá trình train](docs/training-story.vi.md)**: từng vòng, những gì không hiệu quả và cách kiểm
tra model. Bộ train có 8.116 câu hỏi trên 146 database. Phần kiểm tra dùng 1.405 câu trên 25
database khác. Train bằng GPU miễn phí của Kaggle.

## Hạn chế

- **Với database mới, khoảng 3 trên 10 câu trả lời bị sai**, và phần lớn câu SQL sai vẫn chạy được. Hãy
  xem lại SQL trước khi tin một con số.
- Yếu nhất ở câu vừa nối bảng vừa sắp xếp (đúng 12 trên 36) và phép tập hợp như `INTERSECT` (đúng 20
  trên 42).
- Chỉ viết SQLite và không nhớ câu hỏi trước.

## Phát triển

```bash
uv run ruff check . && uv run pytest     # không cần GPU hay API key
```

Notebook train nằm trong [notebooks/](notebooks/). Cách tạo lại dữ liệu: [docs/data.md](docs/data.md).

## Giấy phép

Code và model: Apache 2.0. Dữ liệu tạo ra: CC BY-SA 4.0. Nguồn và điều khoản:
[docs/licenses.md](docs/licenses.md).
