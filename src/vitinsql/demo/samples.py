"""Display names and example questions of the hand-made databases."""

from __future__ import annotations

from vitinsql.db import Schema

NAMES = {
    "ban_hang": "Cửa hàng điện tử",
    "nhan_su": "Nhân sự công ty",
    "quan_an": "Chuỗi quán ăn",
    "thu_vien": "Thư viện",
    "truong_hoc": "Trường đại học",
}

QUESTIONS = {
    "ban_hang": [
        "Có bao nhiêu khách hàng ở Hà Nội?",
        "5 sản phẩm có giá cao nhất là gì?",
        "Mỗi thành phố có bao nhiêu khách hàng?",
        "Liệt kê tên và giá các sản phẩm thuộc danh mục Laptop",
    ],
    "nhan_su": [
        "Lương trung bình của nhân viên là bao nhiêu?",
        "Mỗi phòng ban có bao nhiêu nhân viên?",
        "Liệt kê họ tên nhân viên nữ có lương trên 15000000",
        "Nhân viên nào có lương cao nhất?",
    ],
    "quan_an": [
        "Món ăn nào có giá trên 100000?",
        "Có bao nhiêu hóa đơn thanh toán bằng Thẻ?",
        "Mỗi loại món ăn có giá trung bình bao nhiêu?",
        "Liệt kê tên các chi nhánh ở Hà Nội",
    ],
    "thu_vien": [
        "Sách nào có nhiều trang nhất?",
        "Có bao nhiêu bạn đọc có loại thẻ là Giáo viên?",
        "Liệt kê tên các tác giả quốc tịch Việt Nam",
        "Liệt kê tên sách và tên thể loại của từng cuốn",
    ],
    "truong_hoc": [
        "Có bao nhiêu sinh viên quê ở Cần Thơ?",
        "Mỗi khoa có bao nhiêu giảng viên?",
        "Liệt kê tên các môn học có 3 tín chỉ",
        "Lớp nào có nhiều sinh viên nhất?",
    ],
}


def display_name(db_id: str) -> str:
    return NAMES.get(db_id, db_id)


def example_questions(db_id: str, schema: Schema) -> list[str]:
    """Hand-written questions, or simple counting ones for a database we do not know."""
    return QUESTIONS.get(db_id) or [
        f"Bảng {t.name} có bao nhiêu dòng?" for t in schema.tables[:4]
    ]
