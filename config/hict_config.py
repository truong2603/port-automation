"""Cấu hình website, tài khoản và giá trị mặc định cho quy trình HICT.

Thông tin đăng nhập được đọc khi module import. Các trường nghiệp vụ hiện
được lấy từ từng dòng Google Sheets; ``DATA`` chỉ giữ các giá trị mặc định
không thuộc về Booking/Container.
"""

import os

# URL cổng điện tử HICT.
URL = "https://eport.hict.net.vn/"

# Dữ liệu mà automation/hict.py dùng để điền biểu mẫu.
DATA = {
    # Tên tài khoản; có thể thay bằng biến môi trường HICT_USERNAME.
    "username": os.getenv("HICT_USERNAME", "0201816006"),
    # Lưu ý: hiện có fallback mật khẩu ghi trực tiếp trong source.
    # Biến HICT_PASSWORD sẽ thay thế fallback nếu được thiết lập.
    "password": os.getenv("HICT_PASSWORD", "Hict@123"),
    # Mã số thuế dùng ở phần thông tin khách hàng.
    "tax_code": "2803123718",
    # Giá trị HICT mặc định; có thể chỉnh sau khi cần.
    "operation": "HBCX - HẠ BÃI CHỜ XUẤT TÀU",
    "agent_search": "zim",
    "port_from_search": "los",
    "port_to_search": "los",
    # Nơi xác nhận và giá trị trọng lượng.
    "certified_place": "CHUHANG",
    "max_gross": "32.5",
    "gross_weight": "9.6",
}
