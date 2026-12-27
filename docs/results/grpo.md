# GRPO: học tiếp từ SFT v3.1 bằng điểm thưởng thực thi SQL

Đo trên `dev_in_domain` (985 câu), greedy, không thinking, cùng bộ chấm với các bản trước. Mỗi câu
train được model trả lời 4 lần; SQL đúng kết quả được 1 điểm, chạy được nhưng sai 0,1, lỗi 0.

**EX = 752 / 985 = 76,3%** (SFT v3.1: 737 = 74,8%; v2.1: 718 = 72,9%; v1: 697 = 70,8%; gốc: 492 = 49,9%).

So từng câu với v3.1: 23 câu chỉ GRPO đúng, 8 câu chỉ v3.1 đúng (kiểm định dấu hai phía p = 0,011).

## Theo lớp SQL

| Nhóm | n | GRPO | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- | --- |
| ORDER_LIMIT | 95 | 92,6% | 91,6% | 88,4% | 85,3% | 47,4% |
| SELECT_WHERE | 105 | 92,4% | 91,4% | 89,5% | 83,8% | 61,9% |
| AGG_ONLY | 176 | 92,0% | 89,8% | 88,6% | 88,6% | 72,2% |
| SIMPLE | 37 | 83,8% | 83,8% | 83,8% | 73,0% | 43,2% |
| GROUP_HAVING | 63 | 76,2% | 76,2% | 66,7% | 58,7% | 46,0% |
| GROUP_BY | 186 | 69,4% | 66,7% | 67,2% | 69,4% | 46,2% |
| JOIN | 142 | 68,3% | 68,3% | 65,5% | 59,2% | 51,4% |
| SET_OP | 71 | 60,6% | 57,7% | 47,9% | 53,5% | 18,3% |
| NESTED | 79 | 51,9% | 50,6% | 55,7% | 50,6% | 38,0% |
| JOIN_ORDER | 31 | 51,6% | 48,4% | 48,4% | 54,8% | 25,8% |

## Loại lỗi

| Loại | GRPO | v3.1 | v2.1 | v1 | Gốc |
| --- | --- | --- | --- | --- | --- |
| wrong_result | 159 | 168 | 168 | 172 | 281 |
| no_such_column | 56 | 58 | 62 | 78 | 124 |
| empty_output | 15 | 17 | 23 | 29 | 51 |
| no_such_table | 1 | 3 | 7 | 1 | 19 |
| other_error | 1 | 1 | 2 | 4 | 12 |
| syntax_error | 1 | 1 | 4 | 4 | 5 |
| timeout | 0 | 0 | 1 | 0 | 1 |

## Huấn luyện

Notebook Kaggle `04b-grpo-vitinsql` (T4, `configs/grpo.yaml`, `SMOKE = False`):

- 3.957 trên 4.676 câu vừa giới hạn 2048 token. Hỏi thử 4 lần mỗi câu (7.916 giây): 2.624 câu đúng cả
  4 lần, 269 câu sai cả 4 lần, 1.064 câu lúc đúng lúc sai. Chỉ 1.064 câu này được dùng để train.
- 300 bước, 8.541 giây, đỉnh bộ nhớ 11,5 GB. Điểm thưởng trung bình tăng từ 0,69 (50 bước đầu) lên
  0,81 (50 bước cuối). Một câu có thể được học hơn một lần, nên đây không phải thước đo trên câu mới.

## Điều cần nhớ khi đọc

- Một lần chạy duy nhất, chưa lặp với seed khác.
- Chấm lại bằng `vitinsql regrade`: cùng 752.
