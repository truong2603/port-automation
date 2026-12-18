"""Cấu hình website, tài khoản và giá trị mặc định cho quy trình HICT.

Thông tin đăng nhập được đọc khi module import. Các trường nghiệp vụ hiện
được lấy từ từng dòng Google Sheets; ``DATA`` chỉ giữ các giá trị mặc định
không thuộc về Booking/Container.
"""

import os
import common.environment

# URL cổng điện tử HICT.
URL = os.getenv("HICT_URL", "https://eport.hict.net.vn/")

# Dữ liệu mà automation/hict.py dùng để điền biểu mẫu.
DATA = {
    # Tên tài khoản; có thể thay bằng biến môi trường HICT_USERNAME.
    "username": os.getenv("HICT_USERNAME", ""),
    "password": os.getenv("HICT_PASSWORD", ""),
    
    # Giá trị HICT mặc định; có thể chỉnh sau khi cần.
    "operation": os.getenv("HICT_OPERATION", "HBCX - HẠ BÃI CHỜ XUẤT TÀU"),
    "certified_place": os.getenv("HICT_CERTIFIED_PLACE", "CHUHANG"),
}
