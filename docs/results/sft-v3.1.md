# SFT v3.1: thêm 3.045 câu hỏi mới vào dữ liệu train

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng bộ chấm với các bản trước. Train từ
model gốc, cùng cấu hình với v2.1 (`configs/sft_v3_1.yaml`), chỉ khác dữ liệu: 5.071 câu của v2.1,
thêm 1.627 câu dịch lại từ Spider và 1.418 câu nối bảng mới.

**EX = 737 / 985 = 74,8%** (v2.1: 718 = 72,9%; v1: 697 = 70,8%; gốc: 492 = 49,9%).

So từng câu với v2.1: 50 câu chỉ v3.1 đúng, 31 câu chỉ v2.1 đúng (kiểm định dấu hai phía p = 0,045).

## Theo lớp SQL

| Nhóm | n | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| ORDER_LIMIT | 95 | 91,6% | 88,4% | 85,3% | 47,4% |
| SELECT_WHERE | 105 | 91,4% | 89,5% | 83,8% | 61,9% |
| AGG_ONLY | 176 | 89,8% | 88,6% | 88,6% | 72,2% |
| SIMPLE | 37 | 83,8% | 83,8% | 73,0% | 43,2% |
| GROUP_HAVING | 63 | 76,2% | 66,7% | 58,7% | 46,0% |
| JOIN | 142 | 68,3% | 65,5% | 59,2% | 51,4% |
| GROUP_BY | 186 | 66,7% | 67,2% | 69,4% | 46,2% |
| SET_OP | 71 | 57,7% | 47,9% | 53,5% | 18,3% |
| NESTED | 79 | 50,6% | 55,7% | 50,6% | 38,0% |
| JOIN_ORDER | 31 | 48,4% | 48,4% | 54,8% | 25,8% |

JOIN_ORDER không tăng (15/31) dù số câu train của lớp này tăng từ 179 lên 734. NESTED giảm 44 xuống
40 câu trên 79.

INTERSECT (34 câu): v3.1 đúng 25, v2.1 đúng 21, v1 đúng 23.

## Loại lỗi

| Loại | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- |
| wrong_result | 168 | 168 | 172 | 281 |
| no_such_column | 58 | 62 | 78 | 124 |
| empty_output | 17 | 23 | 29 | 51 |
| no_such_table | 3 | 7 | 1 | 19 |
| syntax_error | 1 | 4 | 4 | 5 |
| other_error | 1 | 2 | 4 | 12 |
| timeout | 0 | 1 | 0 | 1 |

## Điều cần nhớ khi đọc

- Một lần chạy duy nhất, chưa lặp với seed khác; chênh lệch nhỏ ở từng lớp có thể là dao động.
- Hai nguồn dữ liệu mới được thêm cùng lúc, nên không biết phần tăng đến từ nguồn nào.

## Huấn luyện

Notebook Kaggle `02d-sft-v3-1-vitinsql` (T4, cùng docker image): 7.761 mẫu (bỏ 355 mẫu dài hơn 3072 token), 2 epoch, 972 bước, 18.577 giây,
train_loss 0,086, đỉnh bộ nhớ 14,5 GB. Chấm lại bằng `vitinsql regrade`: cùng 737.
