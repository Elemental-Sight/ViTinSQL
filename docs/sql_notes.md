# Ghi chú SQL cho người mới

10 câu SQL đáp án thật từ tập dev của Spider (câu hỏi tiếng Việt lấy từ ViSpider dev), mỗi loại
một câu. Mọi kết quả bên dưới đều chạy thật trên database SQLite của Spider bằng
`vitinsql.db.execute_sql`, không viết tay.

Nguồn: Spider (Yu et al., 2018) và ViSpider (`hoadm/vispider`), giấy phép CC BY-SA 4.0.

## Đọc một câu SQL theo thứ tự nào?

Viết thì `SELECT` đứng đầu, nhưng máy xử lý theo thứ tự:

1. `FROM` (và `JOIN`): lấy bảng nào, nối ra sao.
2. `WHERE`: giữ lại những dòng thỏa điều kiện.
3. `GROUP BY`: gom các dòng thành nhóm.
4. `HAVING`: giữ lại những nhóm thỏa điều kiện.
5. `SELECT`: chọn cột (hoặc phép tính như `count(*)`) để trả ra.
6. `ORDER BY`, rồi `LIMIT`: sắp xếp và cắt bớt.

Mẹo: đọc `FROM` trước tiên, câu trả lời sẽ dễ hiểu hơn.

## 1. Lấy vài cột (SIMPLE)

Câu hỏi: *Tuổi và quê hương của mọi giáo viên là gì?* (`spider-dev-00387`, database `course_teach`)

```sql
SELECT Age, Hometown FROM teacher
```

- `teacher(Teacher_ID, Name, Age, Hometown)`; `Teacher_ID` là khóa chính (PK, mỗi dòng một giá trị duy nhất).
- Không có `WHERE` nên trả **mọi dòng**: 7 dòng, ví dụ `('32', 'Blackrod Urban District')`.

## 2. Lọc dòng bằng điều kiện (SELECT_WHERE)

Câu hỏi: *Tên của các giáo viên có độ tuổi 32 hoặc 33 là gì?* (`spider-dev-00391`)

```sql
SELECT Name FROM teacher WHERE Age = 32 OR Age = 33
```

- `WHERE` giữ lại dòng có `Age` bằng 32 **hoặc** 33. Kết quả: `Joseph Huts`, `John Deloor`.
- Lưu ý: cột `Age` có kiểu `TEXT`, nhưng so với số 32 vẫn đúng, vì SQLite tự đổi số thành chữ
  khi so với cột `TEXT`.

## 3. Đếm hoặc tính tổng (AGG_ONLY)

Câu hỏi: *Có bao nhiêu nhạc trưởng?* (`spider-dev-00823`, database `orchestra`)

```sql
SELECT count(*) FROM conductor
```

- `count(*)` đếm số dòng của bảng, kết quả `(12,)`. Các hàm tương tự: `sum`, `avg`, `min`, `max`.
- Hàm gộp biến cả bảng thành **một dòng** duy nhất.

## 4. Sắp xếp (ORDER_LIMIT)

Câu hỏi: *Liệt kê tên các nhạc trưởng theo thứ tự giảm dần của số năm làm việc.* (`spider-dev-00837`)

```sql
SELECT Name FROM conductor ORDER BY Year_of_Work DESC
```

- `ORDER BY ... DESC` là giảm dần (`ASC`, mặc định, là tăng dần). Dòng đầu: `Robert Craft`.
- Thứ tự dòng chỉ có ý nghĩa khi có `ORDER BY`. Bộ chấm của dự án cũng chỉ so sánh thứ tự trong
  trường hợp này.

## 5. Gom nhóm (GROUP_BY)

Câu hỏi: *Hiển thị tất cả các template id và số lượng documents sử dụng mỗi template.*
(`spider-dev-00310`, database `cre_Doc_Template_Mgt`)

```sql
SELECT template_id, count(*) FROM Documents GROUP BY template_id
```

- `GROUP BY` gom các dòng có cùng `template_id` thành một nhóm; `count(*)` đếm trong từng nhóm.
- 12 dòng kết quả, mỗi dòng một nhóm, ví dụ `(1, 1), (4, 1), (6, 1)`.
- Quy tắc: cột trong `SELECT` hoặc nằm trong `GROUP BY`, hoặc phải nằm trong hàm gộp.

## 6. Lọc nhóm (GROUP_HAVING)

Câu hỏi: *Tên các giải đấu có hơn 10 trận đấu là gì?* (`spider-dev-00447`, database `wta_1`)

```sql
SELECT tourney_name FROM matches GROUP BY tourney_name HAVING count(*) > 10
```

- `HAVING` giống `WHERE` nhưng lọc **nhóm** sau khi gom. `WHERE` không dùng được với `count(*)`
  vì lúc đó chưa có nhóm nào.
- 9 giải thỏa điều kiện, ví dụ `Australian Open`, `Cincinnati`, `French Open`.

## 7. Nối hai bảng (JOIN)

Câu hỏi: *Liệt kê tiêu đề của tất cả các bộ phim hoạt hình được phát trên TV Channel có
series_name là "Sky Radio".* (`spider-dev-00612`, database `tvshow`)

```sql
SELECT T2.Title
FROM TV_Channel AS T1 JOIN Cartoon AS T2 ON T1.id = T2.Channel
WHERE T1.series_name = "Sky Radio"
```

- `Cartoon.Channel` là **khóa ngoại** (FK): nó trỏ tới `TV_Channel.id`. `JOIN ... ON` ghép mỗi
  phim với kênh của nó.
- `AS T1`, `AS T2` là tên tắt cho bảng, để viết `T2.Title` mà không nhầm cột trùng tên.
- Kết quả 2 dòng: `The Rise of the Blue Beetle!`, `Return of the Fearsome Fangs!`.
- `"Sky Radio"` trong dấu nháy kép vẫn được hiểu là chuỗi. SQL chuẩn dùng nháy đơn
  (`'Sky Radio'`), SQLite chấp nhận cả hai; Spider hay dùng nháy kép.

## 8. Nối rồi sắp xếp, lấy một dòng (JOIN_ORDER)

Câu hỏi: *Tìm tên của nhân viên đã nhận khoản bonus một lần cao nhất.* (`spider-dev-00280`,
database `employee_hire_evaluation`)

```sql
SELECT t1.name
FROM employee AS t1 JOIN evaluation AS t2 ON t1.Employee_ID = t2.Employee_ID
ORDER BY t2.bonus DESC LIMIT 1
```

- Tên nằm ở `employee`, còn tiền thưởng nằm ở `evaluation`, nên phải nối bằng `Employee_ID`.
- `ORDER BY bonus DESC LIMIT 1` lấy dòng có bonus cao nhất: `Louis Deacon`.
- Hai cột `Employee_ID` khác kiểu (`INT` và `TEXT`) nhưng nối vẫn chạy.

## 9. Truy vấn lồng nhau (NESTED)

Câu hỏi: *Có bao nhiêu con chó chưa từng trải qua bất kỳ treatment nào?* (`spider-dev-00979`,
database `dog_kennels`)

```sql
SELECT count(*) FROM Dogs WHERE dog_id NOT IN (SELECT dog_id FROM Treatments)
```

- Truy vấn trong ngoặc (truy vấn con) chạy trước, trả danh sách `dog_id` đã được điều trị.
  Truy vấn ngoài đếm những con chó **không nằm** trong danh sách đó. Kết quả `(6,)`.
- Cẩn thận: nếu truy vấn con trả về `NULL`, `NOT IN` sẽ không trả dòng nào. Đây là bẫy kinh điển.

## 10. Phép toán tập hợp (SET_OP)

Câu hỏi: *Liệt kê tên của tất cả các người chiến thắng đã thi đấu cả năm 2013 và năm 2016.*
(`spider-dev-00448`, database `wta_1`)

```sql
SELECT winner_name FROM matches WHERE YEAR = 2013
INTERSECT
SELECT winner_name FROM matches WHERE YEAR = 2016
```

- `INTERSECT` giữ những dòng có trong **cả hai** kết quả. 5 người, ví dụ `Angelique Kerber`,
  `Serena Williams`. Hai phép khác: `UNION` (gộp, bỏ trùng) và `EXCEPT` (có ở vế trái, không có
  ở vế phải).
- `YEAR` viết hoa vẫn khớp cột `year`: SQLite không phân biệt hoa thường với tên cột và từ khóa.

## Chạy thử câu SQL

```python
from vitinsql.db import execute_sql

db = "data/spider/spider_data/database/course_teach/course_teach.sqlite"
print(execute_sql(db, "SELECT Name FROM teacher WHERE Age = 32 OR Age = 33").rows)
```

`execute_sql` mở database ở chế độ chỉ đọc nên không thể làm hỏng dữ liệu.
