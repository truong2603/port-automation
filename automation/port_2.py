"""Quy trình placeholder cho cảng thứ hai, chưa tự động hóa website."""

from common.helpers import post_status

def run(toolbar):
    """Báo rằng quy trình cảng 2 chưa được triển khai.

    Args:
        toolbar: Toolbar nhận thông báo trạng thái.
    """
    post_status(toolbar, "Cảng 2 chưa được cấu hình. Thêm quy trình riêng vào automation/port_2.py.")
