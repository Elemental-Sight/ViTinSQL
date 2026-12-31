# ViTinSQL được train như thế nào

[Về trang chính](../README.vi.md) | [English](training-story.md)

![Tỷ lệ đúng sau mỗi vòng](images/results-vi.svg)

Lần train đầu tiên làm phần nối bảng *tệ hơn* cả khi chưa train. Mọi thứ sau đó đều theo một vòng lặp: đọc
các câu sai, tìm nguyên nhân, sửa dữ liệu hoặc phương pháp, train lại, rồi đo trên đúng bộ câu hỏi cũ. Vòng
1 đến 4 đều train lại từ model gốc, nên điểm của mỗi vòng phản ánh đúng dữ liệu của vòng đó.

**Vòng 1: dữ liệu có sẵn, và một lỗi ẩn.** Fine-tune trên bộ 5.071 câu hỏi tiếng Việt làm cho các database
Spider. Điểm tăng lên 50,0%, nhưng câu nối bảng trên database mới lại giảm từ 51% xuống 34%. Model đã học
theo thói quen của bộ dữ liệu: quên `DISTINCT`, và đoán mã số thay vì nối bảng để tra.

**Vòng 2: giữ câu hỏi, thay đáp án.** Câu hỏi không có vấn đề, đáp án mới có. DeepSeek trả lời lại cả 5.071
câu, và SQL của nó chỉ thay SQL cũ khi hai câu cho cùng kết quả (4.177 câu, tức 82%). Câu nối bảng tăng từ
34% lên 66%, điểm chung lên 64,3%.

**Vòng 3: sửa chỗ thầy dạy lệch.** DeepSeek hay tránh dùng `INTERSECT`, nên model cũng bỏ luôn và chỉ đúng 2
trên 20 câu cần nó. So kết quả không phát hiện được lỗi này, vì SQL viết lại vẫn đúng. Chúng tôi thêm quy
tắc phải giữ `INTERSECT` và chỉ đổi 98 đáp án. Số câu đúng tăng lên 11 trên 20.

**Vòng 4: thêm dữ liệu đúng chỗ còn yếu.** DeepSeek dịch thêm câu hỏi Spider và viết câu mới cần nối
bảng. Mỗi câu chỉ được giữ khi DeepSeek, chỉ nhìn câu hỏi, cũng ra đúng kết quả mong đợi: 1.627 câu dịch và
1.418 câu tự viết đạt, một phần ba số câu tự viết bị loại. Bộ train tăng lên 8.116 câu, điểm lên 69,3%.

**Vòng 5: học từ chính bài làm của mình.** Bắt đầu từ bản vòng 4, model trả lời 3.957 câu trong bộ train, mỗi
câu bốn lần. Chúng tôi giữ 1.064 câu lúc đúng lúc sai, vì câu luôn đúng hay luôn sai thì không dạy được gì,
rồi thưởng cho SQL chạy ra đúng kết quả (GRPO). Mức tăng nhỏ trên database mới (thêm 3 câu đúng), rõ hơn
trên Spider (thêm 15 câu).

**Nén.** Bản 8-bit giữ được độ chính xác. Con số 70,7% so với 70,0% là ngẫu nhiên, không phải tốt lên: 9 câu
thành đúng, 6 câu thành sai, còn trên Spider thì kém một câu. Bản 4-bit nhẹ hơn nhưng kém 3 đến 4 điểm, quá mức 1 điểm đặt ra
từ trước, nên bản chính là 8-bit.

## Những gì không hiệu quả

- **Thêm dữ liệu không chữa được mọi thứ.** Hơn 500 câu mới vừa nối bảng vừa sắp xếp chỉ đưa nhóm này từ 10
  lên 12 trên 36 câu, còn `INTERSECT` ở vòng 4 tụt lại từ 11 xuống 6 trên 20.
- **Lần đo đầu trên database mới chỉ ra 8,8%.** Model không hỏng: sau khi nạp lại từ file, nó không biết dừng
  ở đâu. Sửa ký hiệu dừng xong mới đo được đúng.

## Dữ liệu

| Bộ | Số câu hỏi | Số database | Dùng để |
| --- | --- | --- | --- |
| Câu hỏi tiếng Việt có sẵn cho Spider | 5.071 | | train |
| Câu hỏi Spider do DeepSeek dịch | 1.627 | | train |
| Câu nối bảng do DeepSeek viết | 1.418 | | train |
| **Tổng bộ train** | **8.116** | **146** | vòng 4 |
| Bộ dev của Spider | 985 | 20 | kiểm tra |
| Các database tiếng Việt tự tạo | 420 | 5 | kiểm tra |

Trong bộ train, 7.204 đáp án do DeepSeek viết, 912 đáp án giữ SQL gốc. Câu quá dài so với giới hạn đầu vào
bị bỏ ra, nên vòng 4 train trên 7.761 câu. Vòng 5 lấy câu hỏi từ nhóm 5.071 câu đầu.

## Kiểm tra bằng gì

Database của Spider đặt tên bảng bằng tiếng Anh, nên chúng tôi tự tạo năm database tiếng Việt (cửa hàng,
chuỗi quán ăn, công ty, trường đại học, thư viện) với các mẫu SQL viết tay. DeepSeek diễn đạt lại câu hỏi,
DeepSeek và GPT mỗi bên kiểm tra cả 420 câu, câu nào đáng ngờ thì người duyệt lại.

Train bằng GPU miễn phí của Kaggle. Không database nào vừa dùng để train vừa dùng để kiểm tra, có test tự
động canh việc này. Sau mỗi vòng chúng tôi có xem kết quả kiểm tra để quyết định sửa gì, nên trên dữ liệu
của bạn điểm có thể thấp hơn một chút. Đọc thêm [lý do của từng lựa chọn](decisions.md) và
[nhật ký đầy đủ](devlog.md) (hai file này viết bằng tiếng Anh).
