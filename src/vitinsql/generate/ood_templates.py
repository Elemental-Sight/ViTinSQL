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
             "Doanh thu của từng chi nhánh là bao nhiêu, xếp từ cao xuống thấp?"),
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
             "SELECT ho_ten, luong FROM nhan_vien WHERE luong > (SELECT AVG(luong) FROM nhan_vien)",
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

TEMPLATES: dict[str, list[Template]] = {
    "ban_hang": BAN_HANG,
    "quan_an": QUAN_AN,
    "nhan_su": NHAN_SU,
}
