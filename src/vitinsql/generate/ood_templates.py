"""Hand-written gold SQL templates for the custom databases (see `ood_sql.py` for the format).

Every query was written for one schema and is checked by executing it; nothing here comes from an
LLM. `sql_class` uses the same labels as the in-domain dev set, so reports can be compared.
"""

from __future__ import annotations

from vitinsql.generate.ood_sql import Template

_DATES_BH = [("2023-01-01", "ngày 01/01/2023"), ("2024-01-01", "ngày 01/01/2024")]
_MONTHS_QA = [("2025-03", "tháng 3/2025"), ("2025-06", "tháng 6/2025"), ("2025-09", "tháng 9/2025")]
_DATES_NS = [("2023-01-01", "ngày 01/01/2023"), ("2024-01-01", "ngày 01/01/2024")]

BAN_HANG = [
    Template("bh_simple_cat", "SIMPLE",
             "SELECT ten_danh_muc FROM danh_muc",
             "Cửa hàng có những danh mục sản phẩm nào?"),
    Template("bh_simple_price", "SIMPLE",
             "SELECT ten_san_pham, gia FROM san_pham",
             "Cho biết tên và giá của tất cả sản phẩm."),
    Template("bh_where_city", "SELECT_WHERE",
             "SELECT ho_ten FROM khach_hang WHERE thanh_pho = {city}",
             "Những khách hàng nào sống ở {city}?",
             {"city": "khach_hang.thanh_pho"}),
    Template("bh_where_price", "SELECT_WHERE",
             "SELECT ten_san_pham FROM san_pham WHERE gia > {price}",
             "Sản phẩm nào có giá trên {price} đồng?",
             {"price": [1000000, 5000000, 10000000]}),
    Template("bh_where_stock", "SELECT_WHERE",
             "SELECT ten_san_pham FROM san_pham WHERE ton_kho = 0",
             "Sản phẩm nào đã hết hàng trong kho?"),
    Template("bh_count_status", "AGG_ONLY",
             "SELECT COUNT(*) FROM don_hang WHERE trang_thai = {status}",
             "Có bao nhiêu đơn hàng đang ở trạng thái \"{status}\"?",
             {"status": "don_hang.trang_thai"}),
    Template("bh_avg_price", "AGG_ONLY",
             "SELECT AVG(gia) FROM san_pham",
             "Giá trung bình của các sản phẩm là bao nhiêu?"),
    Template("bh_count_signup", "AGG_ONLY",
             "SELECT COUNT(*) FROM khach_hang WHERE ngay_dang_ky >= {date}",
             "Có bao nhiêu khách hàng đăng ký từ {date} trở đi?",
             {"date": _DATES_BH}),
    Template("bh_group_city", "GROUP_BY",
             "SELECT thanh_pho, COUNT(*) FROM khach_hang GROUP BY thanh_pho",
             "Mỗi thành phố có bao nhiêu khách hàng?"),
    Template("bh_group_status", "GROUP_BY",
             "SELECT trang_thai, COUNT(*) FROM don_hang GROUP BY trang_thai",
             "Đếm số đơn hàng theo từng trạng thái."),
    Template("bh_group_cat", "GROUP_BY",
             "SELECT d.ten_danh_muc, COUNT(*) FROM san_pham s "
             "JOIN danh_muc d ON s.ma_danh_muc = d.ma_danh_muc GROUP BY d.ma_danh_muc",
             "Mỗi danh mục có bao nhiêu sản phẩm?"),
    Template("bh_having_orders", "GROUP_HAVING",
             "SELECT k.ho_ten FROM khach_hang k JOIN don_hang d "
             "ON k.ma_khach_hang = d.ma_khach_hang GROUP BY k.ma_khach_hang "
             "HAVING COUNT(*) >= {n}",
             "Những khách hàng nào đã đặt ít nhất {n} đơn hàng?",
             {"n": [4, 5, 6]}),
    Template("bh_top3_price", "ORDER_LIMIT",
             "SELECT ten_san_pham, gia FROM san_pham ORDER BY gia DESC LIMIT 3",
             "Ba sản phẩm đắt nhất là những sản phẩm nào, giá bao nhiêu?",
             tie_key="SELECT gia FROM san_pham ORDER BY gia DESC"),
    Template("bh_cheapest", "ORDER_LIMIT",
             "SELECT ten_san_pham FROM san_pham ORDER BY gia ASC LIMIT 1",
             "Sản phẩm nào rẻ nhất?",
             tie_key="SELECT gia FROM san_pham ORDER BY gia ASC"),
    Template("bh_first_signup", "ORDER_LIMIT",
             "SELECT ho_ten, ngay_dang_ky FROM khach_hang ORDER BY ngay_dang_ky ASC LIMIT 1",
             "Khách hàng nào đăng ký sớm nhất, vào ngày nào?",
             tie_key="SELECT ngay_dang_ky FROM khach_hang ORDER BY ngay_dang_ky ASC"),
    Template("bh_join_cat", "JOIN",
             "SELECT s.ten_san_pham FROM san_pham s JOIN danh_muc d "
             "ON s.ma_danh_muc = d.ma_danh_muc WHERE d.ten_danh_muc = {cat}",
             "Liệt kê các sản phẩm thuộc danh mục {cat}.",
             {"cat": "danh_muc.ten_danh_muc"}),
    Template("bh_join_status_city", "JOIN",
             "SELECT DISTINCT k.ho_ten FROM khach_hang k JOIN don_hang d "
             "ON k.ma_khach_hang = d.ma_khach_hang "
             "WHERE d.trang_thai = {status} AND k.thanh_pho = {city}",
             "Những khách hàng nào ở {city} có đơn hàng trạng thái \"{status}\"?",
             {"status": "don_hang.trang_thai", "city": "khach_hang.thanh_pho"}),
    Template("bh_best_seller", "JOIN_ORDER",
             "SELECT s.ten_san_pham, SUM(c.so_luong) AS tong FROM chi_tiet_don_hang c "
             "JOIN san_pham s ON c.ma_san_pham = s.ma_san_pham "
             "GROUP BY s.ma_san_pham ORDER BY tong DESC LIMIT 1",
             "Sản phẩm nào bán được nhiều nhất tính theo tổng số lượng, và bán được bao nhiêu?",
             tie_key="SELECT SUM(so_luong) AS tong FROM chi_tiet_don_hang "
                     "GROUP BY ma_san_pham ORDER BY tong DESC"),
    Template("bh_top_spenders", "JOIN_ORDER",
             "SELECT k.ho_ten, SUM(c.so_luong * c.don_gia) AS tong FROM khach_hang k "
             "JOIN don_hang d ON k.ma_khach_hang = d.ma_khach_hang "
             "JOIN chi_tiet_don_hang c ON d.ma_don_hang = c.ma_don_hang "
             "WHERE d.trang_thai = 'Đã giao' GROUP BY k.ma_khach_hang ORDER BY tong DESC LIMIT 3",
             "Ba khách hàng chi nhiều tiền nhất cho các đơn đã giao là ai, mỗi người chi bao "
             "nhiêu?",
             tie_key="SELECT SUM(c.so_luong * c.don_gia) AS tong FROM don_hang d "
                     "JOIN chi_tiet_don_hang c ON d.ma_don_hang = c.ma_don_hang "
                     "WHERE d.trang_thai = 'Đã giao' GROUP BY d.ma_khach_hang ORDER BY tong DESC"),
    Template("bh_above_avg", "NESTED",
             "SELECT ten_san_pham FROM san_pham WHERE gia > (SELECT AVG(gia) FROM san_pham)",
             "Những sản phẩm nào có giá cao hơn giá trung bình?"),
    Template("bh_no_order", "NESTED",
             "SELECT ho_ten FROM khach_hang "
             "WHERE ma_khach_hang NOT IN (SELECT ma_khach_hang FROM don_hang)",
             "Khách hàng nào chưa từng đặt đơn hàng nào?"),
    Template("bh_both_status", "SET_OP",
             "SELECT k.ho_ten FROM khach_hang k JOIN don_hang d "
             "ON k.ma_khach_hang = d.ma_khach_hang WHERE d.trang_thai = 'Đã giao' "
             "INTERSECT SELECT k.ho_ten FROM khach_hang k JOIN don_hang d "
             "ON k.ma_khach_hang = d.ma_khach_hang WHERE d.trang_thai = 'Đã hủy'",
             "Khách hàng nào vừa có đơn đã giao vừa có đơn bị hủy?"),
    Template("bh_city_both_gender", "SET_OP",
             "SELECT thanh_pho FROM khach_hang WHERE gioi_tinh = 'Nam' "
             "INTERSECT SELECT thanh_pho FROM khach_hang WHERE gioi_tinh = 'Nữ'",
             "Thành phố nào có cả khách hàng nam và khách hàng nữ?"),
]

QUAN_AN = [
    Template("qa_simple_menu", "SIMPLE",
             "SELECT ten_mon, gia FROM mon_an",
             "Cho biết tên và giá của tất cả các món trong thực đơn."),
    Template("qa_simple_branch", "SIMPLE",
             "SELECT ten_chi_nhanh, thanh_pho FROM chi_nhanh",
             "Quán có những chi nhánh nào, mỗi chi nhánh ở thành phố nào?"),
    Template("qa_where_type", "SELECT_WHERE",
             "SELECT ten_mon FROM mon_an WHERE loai = {loai}",
             "Những món nào thuộc loại \"{loai}\"?",
             {"loai": "mon_an.loai"}),
    Template("qa_where_price", "SELECT_WHERE",
             "SELECT ten_mon, gia FROM mon_an WHERE gia < {price}",
             "Những món nào có giá dưới {price} đồng, giá bao nhiêu?",
             {"price": [30000, 50000]}),
    Template("qa_count_pay", "AGG_ONLY",
             "SELECT COUNT(*) FROM hoa_don WHERE hinh_thuc_thanh_toan = {pay}",
             "Có bao nhiêu hóa đơn được thanh toán bằng hình thức \"{pay}\"?",
             {"pay": "hoa_don.hinh_thuc_thanh_toan"}),
    Template("qa_sum_seats", "AGG_ONLY",
             "SELECT SUM(so_cho) FROM ban",
             "Tổng số chỗ ngồi của tất cả các bàn là bao nhiêu?"),
    Template("qa_count_month", "AGG_ONLY",
             "SELECT COUNT(*) FROM hoa_don WHERE substr(ngay, 1, 7) = {month}",
             "Trong {month} quán có bao nhiêu hóa đơn?",
             {"month": _MONTHS_QA}),
    Template("qa_group_type", "GROUP_BY",
             "SELECT loai, COUNT(*) FROM mon_an GROUP BY loai",
             "Mỗi loại món có bao nhiêu món?"),
    Template("qa_group_pay", "GROUP_BY",
             "SELECT hinh_thuc_thanh_toan, COUNT(*) FROM hoa_don GROUP BY hinh_thuc_thanh_toan",
             "Mỗi hình thức thanh toán được dùng cho bao nhiêu hóa đơn?"),
    Template("qa_group_tables", "GROUP_BY",
             "SELECT c.ten_chi_nhanh, COUNT(*) FROM ban b "
             "JOIN chi_nhanh c ON b.ma_chi_nhanh = c.ma_chi_nhanh GROUP BY c.ma_chi_nhanh",
             "Mỗi chi nhánh có bao nhiêu bàn?"),
    Template("qa_having_avg", "GROUP_HAVING",
             "SELECT loai FROM mon_an GROUP BY loai HAVING AVG(gia) > {price}",
             "Loại món nào có giá trung bình trên {price} đồng?",
             {"price": [30000, 50000, 100000]}),
    Template("qa_top3_price", "ORDER_LIMIT",
             "SELECT ten_mon, gia FROM mon_an ORDER BY gia DESC LIMIT 3",
             "Ba món đắt nhất là món nào, giá bao nhiêu?",
             tie_key="SELECT gia FROM mon_an ORDER BY gia DESC"),
    Template("qa_cheapest_type", "ORDER_LIMIT",
             "SELECT ten_mon FROM mon_an WHERE loai = {loai} ORDER BY gia ASC LIMIT 1",
             "Trong các món loại \"{loai}\", món nào rẻ nhất?",
             {"loai": "mon_an.loai"},
             tie_key="SELECT gia FROM mon_an WHERE loai = {loai} ORDER BY gia ASC"),
    Template("qa_join_branch_tables", "JOIN",
             "SELECT b.ma_ban, b.so_cho FROM ban b JOIN chi_nhanh c "
             "ON b.ma_chi_nhanh = c.ma_chi_nhanh WHERE c.ten_chi_nhanh = {cn}",
             "{cn} có những bàn nào, mỗi bàn bao nhiêu chỗ?",
             {"cn": "chi_nhanh.ten_chi_nhanh"}),
    Template("qa_join_day", "JOIN",
             "SELECT DISTINCT m.ten_mon FROM chi_tiet_hoa_don ct "
             "JOIN mon_an m ON ct.ma_mon = m.ma_mon "
             "JOIN hoa_don h ON ct.ma_hoa_don = h.ma_hoa_don WHERE h.ngay = {date}",
             "Những món nào đã được gọi trong ngày {date}?",
             {"date": "hoa_don.ngay"}),
    Template("qa_top3_dishes", "JOIN_ORDER",
             "SELECT m.ten_mon, SUM(ct.so_luong) AS tong FROM chi_tiet_hoa_don ct "
             "JOIN mon_an m ON ct.ma_mon = m.ma_mon GROUP BY m.ma_mon ORDER BY tong DESC LIMIT 3",
             "Ba món được gọi nhiều nhất là món nào, mỗi món được gọi bao nhiêu suất?",
             tie_key="SELECT SUM(so_luong) AS tong FROM chi_tiet_hoa_don "
                     "GROUP BY ma_mon ORDER BY tong DESC"),
    Template("qa_revenue_branch", "JOIN_ORDER",
             "SELECT c.ten_chi_nhanh, SUM(ct.so_luong * m.gia) AS doanh_thu "
             "FROM chi_tiet_hoa_don ct JOIN mon_an m ON ct.ma_mon = m.ma_mon "
             "JOIN hoa_don h ON ct.ma_hoa_don = h.ma_hoa_don JOIN ban b ON h.ma_ban = b.ma_ban "
             "JOIN chi_nhanh c ON b.ma_chi_nhanh = c.ma_chi_nhanh "
             "GROUP BY c.ma_chi_nhanh ORDER BY doanh_thu DESC",
             "Doanh thu của từng chi nhánh là bao nhiêu, xếp từ cao xuống thấp?",
             tie_key="SELECT SUM(ct.so_luong * m.gia) AS doanh_thu FROM chi_tiet_hoa_don ct "
                     "JOIN mon_an m ON ct.ma_mon = m.ma_mon "
                     "JOIN hoa_don h ON ct.ma_hoa_don = h.ma_hoa_don "
                     "JOIN ban b ON h.ma_ban = b.ma_ban "
                     "GROUP BY b.ma_chi_nhanh ORDER BY doanh_thu DESC"),
    Template("qa_never_ordered", "NESTED",
             "SELECT ten_mon FROM mon_an WHERE ma_mon NOT IN (SELECT ma_mon FROM chi_tiet_hoa_don)",
             "Món nào chưa từng được khách gọi?"),
    Template("qa_above_type_avg", "NESTED",
             "SELECT ten_mon FROM mon_an WHERE loai = {loai} "
             "AND gia > (SELECT AVG(gia) FROM mon_an WHERE loai = {loai})",
             "Trong các món loại \"{loai}\", món nào đắt hơn giá trung bình của loại đó?",
             {"loai": "mon_an.loai"}),
    Template("qa_type_or_pricey", "SET_OP",
             "SELECT ten_mon FROM mon_an WHERE loai = {loai} "
             "UNION SELECT ten_mon FROM mon_an WHERE gia > 100000",
             "Liệt kê các món thuộc loại \"{loai}\" hoặc có giá trên 100.000 đồng.",
             {"loai": "mon_an.loai"}),
    Template("qa_table_no_pay", "SET_OP",
             "SELECT ma_ban FROM ban EXCEPT SELECT ma_ban FROM hoa_don "
             "WHERE hinh_thuc_thanh_toan = {pay}",
             "Bàn nào chưa từng có hóa đơn thanh toán bằng hình thức \"{pay}\"?",
             {"pay": "hoa_don.hinh_thuc_thanh_toan"}),
    Template("qa_type_both", "SET_OP",
             "SELECT loai FROM mon_an WHERE gia < 30000 "
             "INTERSECT SELECT loai FROM mon_an WHERE gia > 60000",
             "Loại món nào vừa có món giá dưới 30.000 đồng vừa có món giá trên 60.000 đồng?"),
]

NHAN_SU = [
    Template("ns_simple_dept", "SIMPLE",
             "SELECT ten_phong_ban, thanh_pho FROM phong_ban",
             "Công ty có những phòng ban nào, mỗi phòng ban đặt ở thành phố nào?"),
    Template("ns_simple_role", "SIMPLE",
             "SELECT ten_chuc_vu, luong_co_ban FROM chuc_vu",
             "Liệt kê các chức vụ và lương cơ bản của từng chức vụ."),
    Template("ns_where_joined", "SELECT_WHERE",
             "SELECT ho_ten FROM nhan_vien WHERE ngay_vao_lam >= {date}",
             "Những nhân viên nào vào làm từ {date} trở đi?",
             {"date": _DATES_NS}),
    Template("ns_where_salary", "SELECT_WHERE",
             "SELECT ho_ten, luong FROM nhan_vien WHERE luong > {sal}",
             "Nhân viên nào có lương trên {sal} đồng, lương bao nhiêu?",
             {"sal": [20000000, 30000000, 40000000]}),
    Template("ns_where_no_manager", "SELECT_WHERE",
             "SELECT ho_ten FROM nhan_vien WHERE ma_quan_ly IS NULL",
             "Nhân viên nào không có người quản lý trực tiếp?"),
    Template("ns_count_gender", "AGG_ONLY",
             "SELECT COUNT(*) FROM nhan_vien WHERE gioi_tinh = {gt}",
             "Công ty có bao nhiêu nhân viên {gt}?",
             {"gt": [("Nam", "nam"), ("Nữ", "nữ")]}),
    Template("ns_max_min", "AGG_ONLY",
             "SELECT MAX(luong), MIN(luong) FROM nhan_vien",
             "Mức lương cao nhất và thấp nhất trong công ty là bao nhiêu?"),
    Template("ns_count_reason", "AGG_ONLY",
             "SELECT COUNT(*) FROM nghi_phep WHERE ly_do = {ld}",
             "Có bao nhiêu lượt nghỉ với lý do \"{ld}\"?",
             {"ld": "nghi_phep.ly_do"}),
    Template("ns_group_dept", "GROUP_BY",
             "SELECT p.ten_phong_ban, COUNT(*) FROM nhan_vien n "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban GROUP BY p.ma_phong_ban",
             "Mỗi phòng ban có bao nhiêu nhân viên?"),
    Template("ns_group_avg_salary", "GROUP_BY",
             "SELECT p.ten_phong_ban, AVG(n.luong) FROM nhan_vien n "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban GROUP BY p.ma_phong_ban",
             "Lương trung bình của từng phòng ban là bao nhiêu?"),
    Template("ns_group_reason", "GROUP_BY",
             "SELECT ly_do, COUNT(*) FROM nghi_phep GROUP BY ly_do",
             "Đếm số lượt nghỉ theo từng lý do."),
    Template("ns_having_dept", "GROUP_HAVING",
             "SELECT p.ten_phong_ban FROM nhan_vien n "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban GROUP BY p.ma_phong_ban "
             "HAVING COUNT(*) > {n}",
             "Phòng ban nào có hơn {n} nhân viên?",
             {"n": [5, 10, 15]}),
    Template("ns_top3_salary", "ORDER_LIMIT",
             "SELECT ho_ten, luong FROM nhan_vien ORDER BY luong DESC LIMIT 3",
             "Ba nhân viên có lương cao nhất là ai, lương bao nhiêu?",
             tie_key="SELECT luong FROM nhan_vien ORDER BY luong DESC"),
    Template("ns_youngest", "ORDER_LIMIT",
             "SELECT ho_ten, ngay_sinh FROM nhan_vien ORDER BY ngay_sinh DESC LIMIT 1",
             "Nhân viên trẻ nhất là ai, sinh ngày nào?",
             tie_key="SELECT ngay_sinh FROM nhan_vien ORDER BY ngay_sinh DESC"),
    Template("ns_join_dept", "JOIN",
             "SELECT n.ho_ten FROM nhan_vien n JOIN phong_ban p "
             "ON n.ma_phong_ban = p.ma_phong_ban WHERE p.ten_phong_ban = {pb}",
             "Những nhân viên nào thuộc bộ phận \"{pb}\"?",
             {"pb": "phong_ban.ten_phong_ban"}),
    Template("ns_join_manager", "JOIN",
             "SELECT n.ho_ten FROM nhan_vien n JOIN nhan_vien q "
             "ON n.ma_quan_ly = q.ma_nhan_vien WHERE q.ho_ten = {name}",
             "Những nhân viên nào do {name} trực tiếp quản lý?",
             {"name": "sql:SELECT q.ho_ten FROM nhan_vien q "
                      "WHERE q.ma_nhan_vien IN (SELECT ma_quan_ly FROM nhan_vien) "
                      "AND (SELECT COUNT(*) FROM nhan_vien x WHERE x.ho_ten = q.ho_ten) = 1 "
                      "ORDER BY q.ho_ten"}),
    Template("ns_join_city_role", "JOIN",
             "SELECT n.ho_ten, c.ten_chuc_vu FROM nhan_vien n "
             "JOIN chuc_vu c ON n.ma_chuc_vu = c.ma_chuc_vu "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban WHERE p.thanh_pho = {city}",
             "Những nhân viên làm việc ở {city} là ai và giữ chức vụ gì?",
             {"city": "phong_ban.thanh_pho"}),
    Template("ns_earliest_dept", "JOIN_ORDER",
             "SELECT n.ho_ten, p.ten_phong_ban FROM nhan_vien n "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban "
             "ORDER BY n.ngay_vao_lam ASC LIMIT 3",
             "Ba nhân viên vào làm sớm nhất là ai, thuộc phòng ban nào?",
             tie_key="SELECT ngay_vao_lam FROM nhan_vien ORDER BY ngay_vao_lam ASC"),
    Template("ns_top_payroll", "JOIN_ORDER",
             "SELECT p.ten_phong_ban, SUM(n.luong) AS tong FROM nhan_vien n "
             "JOIN phong_ban p ON n.ma_phong_ban = p.ma_phong_ban "
             "GROUP BY p.ma_phong_ban ORDER BY tong DESC LIMIT 1",
             "Phòng ban nào có tổng quỹ lương cao nhất, và tổng là bao nhiêu?",
             tie_key="SELECT SUM(luong) AS tong FROM nhan_vien "
                     "GROUP BY ma_phong_ban ORDER BY tong DESC"),
    Template("ns_above_avg", "NESTED",
             "SELECT ho_ten FROM nhan_vien WHERE luong > (SELECT AVG(luong) FROM nhan_vien)",
             "Những ai có lương cao hơn mức lương trung bình của công ty?"),
    Template("ns_never_leave", "NESTED",
             "SELECT ho_ten FROM nhan_vien "
             "WHERE ma_nhan_vien NOT IN (SELECT ma_nhan_vien FROM nghi_phep)",
             "Những nhân viên nào chưa nghỉ lần nào?"),
    Template("ns_managers_on_leave", "SET_OP",
             "SELECT ho_ten FROM nhan_vien WHERE ma_nhan_vien IN "
             "(SELECT ma_quan_ly FROM nhan_vien) "
             "INTERSECT SELECT n.ho_ten FROM nhan_vien n JOIN nghi_phep np "
             "ON n.ma_nhan_vien = np.ma_nhan_vien",
             "Những người quản lý nào đã từng nghỉ phép?"),
]

_TERMS = [("2024-1", "học kỳ 2024-1"), ("2024-2", "học kỳ 2024-2"), ("2025-1", "học kỳ 2025-1")]
_COURSE_GRADES = ("JOIN lop_hoc_phan l ON d.ma_hoc_phan = l.ma_hoc_phan "
                  "JOIN mon_hoc m ON l.ma_mon = m.ma_mon")

TRUONG_HOC = [
    Template("th_simple_khoa", "SIMPLE",
             "SELECT ten_khoa FROM khoa",
             "Trường có những khoa nào?"),
    Template("th_simple_mon", "SIMPLE",
             "SELECT ten_mon, so_tin_chi FROM mon_hoc",
             "Liệt kê các môn học và số tín chỉ của từng môn."),
    Template("th_simple_lop", "SIMPLE",
             "SELECT ten_lop, nam_nhap_hoc FROM lop",
             "Trường có những lớp nào, mỗi lớp nhập học năm nào?"),
    Template("th_where_quequan", "SELECT_WHERE",
             "SELECT ho_ten FROM sinh_vien WHERE que_quan = {qq}",
             "Những sinh viên nào quê ở {qq}?",
             {"qq": "sinh_vien.que_quan"}),
    Template("th_where_no_email", "SELECT_WHERE",
             "SELECT ho_ten FROM giang_vien WHERE email IS NULL",
             "Giảng viên nào chưa có email?"),
    Template("th_where_hocvi", "SELECT_WHERE",
             "SELECT ho_ten FROM giang_vien WHERE hoc_vi = {hv}",
             "Những giảng viên nào có học vị {hv}?",
             {"hv": "giang_vien.hoc_vi"}),
    Template("th_count_credits", "AGG_ONLY",
             "SELECT COUNT(*) FROM mon_hoc WHERE so_tin_chi >= {n}",
             "Có bao nhiêu môn học từ {n} tín chỉ trở lên?",
             {"n": [3, 4]}),
    Template("th_avg_grade", "AGG_ONLY",
             "SELECT AVG(diem) FROM dang_ky",
             "Điểm trung bình của tất cả các lượt học đã có điểm là bao nhiêu?"),
    Template("th_count_ungraded", "AGG_ONLY",
             "SELECT COUNT(*) FROM dang_ky WHERE diem IS NULL",
             "Có bao nhiêu lượt đăng ký học phần chưa có điểm?"),
    Template("th_group_class", "GROUP_BY",
             "SELECT l.ten_lop, COUNT(*) FROM sinh_vien s JOIN lop l ON s.ma_lop = l.ma_lop "
             "GROUP BY l.ma_lop",
             "Mỗi lớp có bao nhiêu sinh viên?"),
    Template("th_group_hocvi", "GROUP_BY",
             "SELECT hoc_vi, COUNT(*) FROM giang_vien GROUP BY hoc_vi",
             "Mỗi học vị có bao nhiêu giảng viên?"),
    Template("th_group_term", "GROUP_BY",
             "SELECT hoc_ky, COUNT(*) FROM lop_hoc_phan GROUP BY hoc_ky",
             "Mỗi học kỳ mở bao nhiêu lớp học phần?"),
    Template("th_having_avg", "GROUP_HAVING",
             "SELECT s.ho_ten FROM sinh_vien s JOIN dang_ky d ON s.ma_sinh_vien = d.ma_sinh_vien "
             "GROUP BY s.ma_sinh_vien HAVING AVG(d.diem) >= {x}",
             "Sinh viên nào có điểm trung bình từ {x} trở lên?",
             {"x": [(8, "8"), (8.5, "8,5")]}),
    Template("th_having_sections", "GROUP_HAVING",
             "SELECT g.ho_ten FROM giang_vien g "
             "JOIN lop_hoc_phan l ON g.ma_giang_vien = l.ma_giang_vien "
             "GROUP BY g.ma_giang_vien HAVING COUNT(*) >= {n}",
             "Giảng viên nào dạy từ {n} lớp học phần trở lên?",
             {"n": [2, 3]}),
    Template("th_oldest3", "ORDER_LIMIT",
             "SELECT ho_ten, ngay_sinh FROM sinh_vien ORDER BY ngay_sinh ASC LIMIT 3",
             "Ba sinh viên lớn tuổi nhất là ai, sinh ngày nào?",
             tie_key="SELECT ngay_sinh FROM sinh_vien ORDER BY ngay_sinh ASC"),
    Template("th_youngest_from", "ORDER_LIMIT",
             "SELECT ho_ten FROM sinh_vien WHERE que_quan = {qq} ORDER BY ngay_sinh DESC LIMIT 1",
             "Sinh viên trẻ nhất quê ở {qq} là ai?",
             {"qq": "sinh_vien.que_quan"},
             tie_key="SELECT ngay_sinh FROM sinh_vien WHERE que_quan = {qq} "
                     "ORDER BY ngay_sinh DESC"),
    Template("th_join_khoa_gv", "JOIN",
             "SELECT g.ho_ten FROM giang_vien g JOIN khoa k ON g.ma_khoa = k.ma_khoa "
             "WHERE k.ten_khoa = {k}",
             "Khoa {k} có những giảng viên nào?",
             {"k": "khoa.ten_khoa"}),
    Template("th_join_class", "JOIN",
             "SELECT s.ho_ten FROM sinh_vien s JOIN lop l ON s.ma_lop = l.ma_lop "
             "WHERE l.ten_lop = {lop}",
             "Lớp {lop} gồm những sinh viên nào?",
             {"lop": "lop.ten_lop"}),
    Template("th_join_term", "JOIN",
             "SELECT m.ten_mon, g.ho_ten FROM lop_hoc_phan l JOIN mon_hoc m ON l.ma_mon = m.ma_mon "
             "JOIN giang_vien g ON l.ma_giang_vien = g.ma_giang_vien WHERE l.hoc_ky = {hk}",
             "Trong {hk} có những môn nào được mở và ai dạy từng môn?",
             {"hk": _TERMS}),
    Template("th_join_online", "JOIN",
             "SELECT m.ten_mon, l.hoc_ky FROM lop_hoc_phan l JOIN mon_hoc m ON l.ma_mon = m.ma_mon "
             "WHERE l.phong IS NULL",
             "Những lớp học phần nào học trực tuyến (không có phòng), là môn gì, học kỳ nào?"),
    Template("th_top_in_course", "JOIN_ORDER",
             "SELECT s.ho_ten, d.diem FROM dang_ky d "
             "JOIN sinh_vien s ON d.ma_sinh_vien = s.ma_sinh_vien " + _COURSE_GRADES + " "
             "WHERE m.ten_mon = {mon} AND d.diem IS NOT NULL ORDER BY d.diem DESC LIMIT 1",
             "Ai đạt điểm cao nhất môn {mon}, được bao nhiêu điểm?",
             {"mon": "mon_hoc.ten_mon"},
             tie_key="SELECT d.diem FROM dang_ky d " + _COURSE_GRADES + " "
                     "WHERE m.ten_mon = {mon} AND d.diem IS NOT NULL ORDER BY d.diem DESC"),
    Template("th_popular_term", "JOIN_ORDER",
             "SELECT m.ten_mon, COUNT(*) AS so_luot FROM dang_ky d " + _COURSE_GRADES + " "
             "WHERE l.hoc_ky = {hk} GROUP BY m.ma_mon ORDER BY so_luot DESC LIMIT 1",
             "Trong {hk}, môn nào có nhiều lượt đăng ký nhất, và bao nhiêu lượt?",
             {"hk": _TERMS},
             tie_key="SELECT COUNT(*) AS so_luot FROM dang_ky d " + _COURSE_GRADES + " "
                     "WHERE l.hoc_ky = {hk} GROUP BY m.ma_mon ORDER BY so_luot DESC"),
    Template("th_khoa_avg", "JOIN_ORDER",
             "SELECT k.ten_khoa, AVG(d.diem) AS tb FROM dang_ky d "
             "JOIN sinh_vien s ON d.ma_sinh_vien = s.ma_sinh_vien "
             "JOIN lop l ON s.ma_lop = l.ma_lop JOIN khoa k ON l.ma_khoa = k.ma_khoa "
             "GROUP BY k.ma_khoa ORDER BY tb DESC",
             "Điểm trung bình của sinh viên từng khoa là bao nhiêu, xếp từ cao xuống thấp?",
             tie_key="SELECT AVG(d.diem) AS tb FROM dang_ky d "
                     "JOIN sinh_vien s ON d.ma_sinh_vien = s.ma_sinh_vien "
                     "JOIN lop l ON s.ma_lop = l.ma_lop GROUP BY l.ma_khoa ORDER BY tb DESC"),
    Template("th_never_enrolled", "NESTED",
             "SELECT ho_ten FROM sinh_vien "
             "WHERE ma_sinh_vien NOT IN (SELECT ma_sinh_vien FROM dang_ky)",
             "Sinh viên nào chưa đăng ký học phần nào?"),
    Template("th_never_opened", "NESTED",
             "SELECT ten_mon FROM mon_hoc WHERE ma_mon NOT IN (SELECT ma_mon FROM lop_hoc_phan)",
             "Môn học nào chưa từng được mở lớp?"),
    Template("th_credits_above_avg", "NESTED",
             "SELECT ten_mon FROM mon_hoc WHERE so_tin_chi > (SELECT AVG(so_tin_chi) FROM mon_hoc)",
             "Những môn nào có số tín chỉ nhiều hơn mức trung bình?"),
    Template("th_both_terms", "SET_OP",
             "SELECT m.ten_mon FROM mon_hoc m JOIN lop_hoc_phan l ON m.ma_mon = l.ma_mon "
             "WHERE l.hoc_ky = {h1} INTERSECT SELECT m.ten_mon FROM mon_hoc m "
             "JOIN lop_hoc_phan l ON m.ma_mon = l.ma_mon WHERE l.hoc_ky = {h2}",
             "Môn nào được mở ở cả {h1} và {h2}?",
             {"h1": _TERMS, "h2": _TERMS},
             symmetric=True),
    Template("th_gv_no_class", "SET_OP",
             "SELECT ho_ten FROM giang_vien EXCEPT SELECT g.ho_ten FROM giang_vien g "
             "JOIN lop_hoc_phan l ON g.ma_giang_vien = l.ma_giang_vien",
             "Giảng viên nào không dạy lớp học phần nào?"),
    Template("th_two_towns", "SET_OP",
             "SELECT ho_ten FROM sinh_vien WHERE que_quan = {q1} "
             "UNION SELECT ho_ten FROM sinh_vien WHERE que_quan = {q2}",
             "Liệt kê các sinh viên quê ở {q1} hoặc ở {q2}.",
             {"q1": "sinh_vien.que_quan", "q2": "sinh_vien.que_quan"},
             symmetric=True),
]

_LOANS_BOOKS = "JOIN sach s ON p.ma_sach = s.ma_sach"
_MONTHS_TV = [
    ("2025-03", "tháng 3/2025"), ("2025-08", "tháng 8/2025"), ("2025-11", "tháng 11/2025"),
]

THU_VIEN = [
    Template("tv_simple_genre", "SIMPLE",
             "SELECT ten_the_loai FROM the_loai",
             "Thư viện có những thể loại sách nào?"),
    Template("tv_simple_author", "SIMPLE",
             "SELECT ho_ten, quoc_tich FROM tac_gia",
             "Liệt kê các tác giả và quốc tịch của họ."),
    Template("tv_simple_shift", "SIMPLE",
             "SELECT ho_ten, ca_lam FROM thu_thu",
             "Thư viện có những thủ thư nào, mỗi người làm ca nào?"),
    Template("tv_where_year", "SELECT_WHERE",
             "SELECT ten_sach FROM sach WHERE nam_xuat_ban >= {y}",
             "Những cuốn sách nào xuất bản từ năm {y} trở đi?",
             {"y": [2020, 2022]}),
    Template("tv_where_card", "SELECT_WHERE",
             "SELECT ho_ten FROM ban_doc WHERE loai_the = {lt}",
             "Những bạn đọc nào dùng thẻ loại \"{lt}\"?",
             {"lt": "ban_doc.loai_the"}),
    Template("tv_where_foreign", "SELECT_WHERE",
             "SELECT ho_ten FROM tac_gia WHERE quoc_tich <> 'Việt Nam'",
             "Những tác giả nào không phải người Việt Nam?"),
    Template("tv_count_out", "AGG_ONLY",
             "SELECT COUNT(*) FROM phieu_muon WHERE ngay_tra IS NULL",
             "Hiện có bao nhiêu lượt mượn sách chưa trả?"),
    Template("tv_sum_copies", "AGG_ONLY",
             "SELECT SUM(so_ban) FROM sach",
             "Thư viện có tổng cộng bao nhiêu bản sách?"),
    Template("tv_count_month", "AGG_ONLY",
             "SELECT COUNT(*) FROM phieu_muon WHERE substr(ngay_muon, 1, 7) = {m}",
             "Trong {m} có bao nhiêu lượt mượn sách?",
             {"m": _MONTHS_TV}),
    Template("tv_group_genre", "GROUP_BY",
             "SELECT t.ten_the_loai, COUNT(*) FROM sach s "
             "JOIN the_loai t ON s.ma_the_loai = t.ma_the_loai GROUP BY t.ma_the_loai",
             "Mỗi thể loại có bao nhiêu đầu sách?"),
    Template("tv_group_card", "GROUP_BY",
             "SELECT loai_the, COUNT(*) FROM ban_doc GROUP BY loai_the",
             "Đếm số bạn đọc theo từng loại thẻ."),
    Template("tv_group_librarian", "GROUP_BY",
             "SELECT t.ho_ten, COUNT(*) FROM phieu_muon p "
             "JOIN thu_thu t ON p.ma_thu_thu = t.ma_thu_thu GROUP BY t.ma_thu_thu",
             "Mỗi thủ thư đã lập bao nhiêu phiếu mượn?"),
    Template("tv_having_reader", "GROUP_HAVING",
             "SELECT b.ho_ten FROM ban_doc b JOIN phieu_muon p ON b.ma_ban_doc = p.ma_ban_doc "
             "GROUP BY b.ma_ban_doc HAVING COUNT(*) >= {n}",
             "Bạn đọc nào đã mượn sách từ {n} lần trở lên?",
             {"n": [7, 8, 9]}),
    Template("tv_having_author", "GROUP_HAVING",
             "SELECT a.ho_ten FROM tac_gia a JOIN sach_tac_gia st ON a.ma_tac_gia = st.ma_tac_gia "
             "GROUP BY a.ma_tac_gia HAVING COUNT(*) >= 2",
             "Tác giả nào có từ 2 cuốn sách trở lên trong thư viện?"),
    Template("tv_thickest3", "ORDER_LIMIT",
             "SELECT ten_sach, so_trang FROM sach ORDER BY so_trang DESC LIMIT 3",
             "Ba cuốn sách dày nhất là cuốn nào, mỗi cuốn bao nhiêu trang?",
             tie_key="SELECT so_trang FROM sach ORDER BY so_trang DESC"),
    Template("tv_first_card", "ORDER_LIMIT",
             "SELECT ho_ten, ngay_cap_the FROM ban_doc ORDER BY ngay_cap_the ASC LIMIT 1",
             "Bạn đọc nào được cấp thẻ sớm nhất, vào ngày nào?",
             tie_key="SELECT ngay_cap_the FROM ban_doc ORDER BY ngay_cap_the ASC"),
    Template("tv_join_by_author", "JOIN",
             "SELECT s.ten_sach FROM sach s JOIN sach_tac_gia st ON s.ma_sach = st.ma_sach "
             "JOIN tac_gia a ON st.ma_tac_gia = a.ma_tac_gia WHERE a.ho_ten = {tg}",
             "Thư viện có những cuốn sách nào của {tg}?",
             {"tg": "tac_gia.ho_ten"}),
    Template("tv_join_authors_of", "JOIN",
             "SELECT a.ho_ten FROM tac_gia a JOIN sach_tac_gia st ON a.ma_tac_gia = st.ma_tac_gia "
             "JOIN sach s ON st.ma_sach = s.ma_sach WHERE s.ten_sach = {ts}",
             "Ai là tác giả của cuốn \"{ts}\"?",
             {"ts": "sql:SELECT s.ten_sach FROM sach s JOIN sach_tac_gia st "
                    "ON s.ma_sach = st.ma_sach GROUP BY s.ma_sach "
                    "ORDER BY COUNT(*) DESC, s.ma_sach LIMIT 4"}),
    Template("tv_join_overdue", "JOIN",
             "SELECT b.ho_ten, s.ten_sach FROM phieu_muon p "
             "JOIN ban_doc b ON p.ma_ban_doc = b.ma_ban_doc " + _LOANS_BOOKS + " "
             "WHERE p.ngay_tra IS NULL AND p.han_tra < '2025-12-31'",
             "Tính đến ngày 31/12/2025, ai đang giữ sách quá hạn chưa trả, và đó là sách gì?"),
    Template("tv_join_reader_books", "JOIN",
             "SELECT DISTINCT s.ten_sach FROM phieu_muon p " + _LOANS_BOOKS + " "
             "JOIN ban_doc b ON p.ma_ban_doc = b.ma_ban_doc WHERE b.ho_ten = {name}",
             "{name} đã từng mượn những cuốn sách nào?",
             {"name": "sql:SELECT b.ho_ten FROM ban_doc b "
                      "WHERE b.ma_ban_doc IN (SELECT ma_ban_doc FROM phieu_muon) "
                      "AND (SELECT COUNT(*) FROM ban_doc x WHERE x.ho_ten = b.ho_ten) = 1 "
                      "ORDER BY b.ho_ten"}),
    Template("tv_most_pages3", "JOIN_ORDER",
             "SELECT b.ho_ten, SUM(s.so_trang) AS tong FROM phieu_muon p "
             "JOIN ban_doc b ON p.ma_ban_doc = b.ma_ban_doc " + _LOANS_BOOKS + " "
             "GROUP BY b.ma_ban_doc ORDER BY tong DESC LIMIT 3",
             "Ba bạn đọc nào đã mượn nhiều trang sách nhất (cộng tất cả lượt mượn), mỗi người "
             "bao nhiêu trang?",
             tie_key="SELECT SUM(s.so_trang) AS tong FROM phieu_muon p " + _LOANS_BOOKS + " "
                     "GROUP BY p.ma_ban_doc ORDER BY tong DESC"),
    Template("tv_genre_loans", "JOIN_ORDER",
             "SELECT t.ten_the_loai, COUNT(*) AS so_lan FROM phieu_muon p " + _LOANS_BOOKS + " "
             "JOIN the_loai t ON s.ma_the_loai = t.ma_the_loai "
             "GROUP BY t.ma_the_loai ORDER BY so_lan DESC",
             "Mỗi thể loại được mượn bao nhiêu lần, xếp từ nhiều đến ít?",
             tie_key="SELECT COUNT(*) AS so_lan FROM phieu_muon p " + _LOANS_BOOKS + " "
                     "GROUP BY s.ma_the_loai ORDER BY so_lan DESC"),
    Template("tv_busiest_librarian", "JOIN_ORDER",
             "SELECT t.ho_ten, COUNT(*) AS so_phieu FROM phieu_muon p "
             "JOIN thu_thu t ON p.ma_thu_thu = t.ma_thu_thu "
             "WHERE substr(p.ngay_muon, 1, 7) = {m} "
             "GROUP BY t.ma_thu_thu ORDER BY so_phieu DESC LIMIT 1",
             "Trong {m}, thủ thư nào lập nhiều phiếu mượn nhất, và lập bao nhiêu phiếu?",
             {"m": _MONTHS_TV + [("2025-05", "tháng 5/2025"), ("2025-10", "tháng 10/2025")]},
             tie_key="SELECT COUNT(*) AS so_phieu FROM phieu_muon "
                     "WHERE substr(ngay_muon, 1, 7) = {m} GROUP BY ma_thu_thu "
                     "ORDER BY so_phieu DESC"),
    Template("tv_never_lent", "NESTED",
             "SELECT ten_sach FROM sach WHERE ma_sach NOT IN (SELECT ma_sach FROM phieu_muon)",
             "Cuốn sách nào chưa từng được cho mượn?"),
    Template("tv_reader_never", "NESTED",
             "SELECT ho_ten FROM ban_doc "
             "WHERE ma_ban_doc NOT IN (SELECT ma_ban_doc FROM phieu_muon)",
             "Bạn đọc nào chưa mượn sách lần nào?"),
    Template("tv_thicker_avg", "NESTED",
             "SELECT ten_sach FROM sach WHERE so_trang > (SELECT AVG(so_trang) FROM sach)",
             "Những cuốn sách nào dày hơn số trang trung bình?"),
    Template("tv_two_genres", "SET_OP",
             "SELECT b.ho_ten FROM ban_doc b JOIN phieu_muon p ON b.ma_ban_doc = p.ma_ban_doc "
             + _LOANS_BOOKS + " JOIN the_loai t ON s.ma_the_loai = t.ma_the_loai "
             "WHERE t.ten_the_loai = {g1} INTERSECT SELECT b.ho_ten FROM ban_doc b "
             "JOIN phieu_muon p ON b.ma_ban_doc = p.ma_ban_doc " + _LOANS_BOOKS + " "
             "JOIN the_loai t ON s.ma_the_loai = t.ma_the_loai WHERE t.ten_the_loai = {g2}",
             "Bạn đọc nào đã mượn cả sách thể loại \"{g1}\" lẫn sách thể loại \"{g2}\"?",
             {"g1": "the_loai.ten_the_loai", "g2": "the_loai.ten_the_loai"},
             symmetric=True),
    Template("tv_genre_quiet", "SET_OP",
             "SELECT ten_the_loai FROM the_loai EXCEPT SELECT t.ten_the_loai FROM the_loai t "
             "JOIN sach s ON t.ma_the_loai = s.ma_the_loai "
             "JOIN phieu_muon p ON s.ma_sach = p.ma_sach WHERE p.ngay_muon >= {d}",
             "Thể loại nào không có lượt mượn nào từ {d} trở đi?",
             {"d": [("2025-11-01", "ngày 01/11/2025"), ("2025-12-01", "ngày 01/12/2025")]}),
    Template("tv_readers_or", "SET_OP",
             "SELECT ho_ten FROM ban_doc WHERE loai_the = 'Giáo viên' "
             "UNION SELECT b.ho_ten FROM ban_doc b JOIN phieu_muon p "
             "ON b.ma_ban_doc = p.ma_ban_doc WHERE p.ngay_tra IS NULL",
             "Liệt kê những bạn đọc dùng thẻ giáo viên hoặc đang mượn sách chưa trả."),
]

TEMPLATES: dict[str, list[Template]] = {
    "ban_hang": BAN_HANG,
    "quan_an": QUAN_AN,
    "nhan_su": NHAN_SU,
    "truong_hoc": TRUONG_HOC,
    "thu_vien": THU_VIEN,
}
