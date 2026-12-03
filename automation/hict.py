"""Quy trình đăng ký giao container hàng xuất trên cổng HICT.

Các hàm trong file phối hợp với ``common.helpers`` để dừng tại checkpoint,
cho phép người dùng kiểm tra/xác thực thủ công, rồi tiếp tục tự động hóa.
Selector và nhãn nút phụ thuộc giao diện website HICT nên cần được kiểm tra
nếu website thay đổi.
"""

from playwright.sync_api import sync_playwright
from config.hict_config import URL, DATA
from common.constants import TIMEOUT
from common.helpers import (
    StopRequested, wait_for_user, post_status,
    fill_if_empty, fill_always, select_if_empty, select_port_if_needed,
    check_if_needed, install_popup_watchers, run_field, run_stage,
)

def login(page, toolbar):
    """Mở HICT và gửi thông tin đăng nhập.

    Mật khẩu được lấy từ cấu hình đã nạp ở thời điểm import module. Sau khi
    bấm đăng nhập, hàm chỉ chờ ngắn; việc xác thực OTP nếu xuất hiện là thao
    tác thủ công, không được tự động giải quyết.

    Args:
        page: Tab Playwright đang dùng cho HICT.
        toolbar: Đối tượng giao diện nhận thông báo trạng thái.

    Raises:
        RuntimeError: Nếu cấu hình mật khẩu rỗng.
        Playwright exception: Nếu website, selector hoặc thao tác bị lỗi.
    """
    post_status(toolbar, "Đang mở website HICT...")
    page.goto(URL, wait_until="domcontentloaded", timeout=TIMEOUT)
    page.locator("#LoginForm #Username").wait_for(state="visible", timeout=TIMEOUT)
    if not DATA["password"]:
        raise RuntimeError("Chưa thiết lập HICT_PASSWORD trong biến môi trường.")
    page.locator("#LoginForm #Username").fill(DATA["username"])
    page.locator("#LoginForm #Password").fill(DATA["password"])
    page.get_by_role("button", name="Đăng nhập").click()
    # Không tự động bỏ qua OTP. Nếu website yêu cầu OTP, người dùng tự xác thực.
    page.wait_for_timeout(2000)

def open_registration(page):
    """Đi từ trang chính tới chức năng đăng ký giao container xuất."""
    # page.get_by_text("CONTAINER HÀNG XUẤT", exact=False).click()
    page.get_by_role("link", name="CONTAINER HÀNG XUẤT").click()
    page.get_by_text("Đăng ký Giao cont hàng cho cảng", exact=False).click()
    page.wait_for_load_state("domcontentloaded")

def customer_information(page, jobs, toolbar):
    """Điền MST từ job đầu tiên một lần nếu trường đang trống.

    Sau đó chuyển giao diện tới phần chi tiết đơn hàng và chờ trường phương
    án vận hành xuất hiện.
    """

    fill_if_empty(page.locator("#CUS_TAXFILENO"), jobs[0]["mst"])

    # page.locator(".panel-body > div:nth-child(3)").click()
    page.locator(".panel-body > div:nth-child(3)").first.click()
    wait_for_user(
        toolbar,
        "Kiểm tra thông tin khách hàng và MST trên website. Nhấn PLAY để tiếp tục lưu.",
    )
    page.get_by_role("button", name="Lưu thông tin").click()
    page.get_by_role("columnheader", name="Column ORDER DETAIL NO").click()
    page.locator("#slxOperMethod").wait_for(state="visible", timeout=TIMEOUT)

def container_fields(page, toolbar, job):
    """Điền cấu hình HICT mặc định và dữ liệu riêng của một dòng Sheet.

    Lỗi trường được báo qua toolbar; nếu có trường lỗi, không tiếp tục để
    người dùng lưu một biểu mẫu chưa hoàn chỉnh.
    """
    fields = [
        ("Phương án hạ", lambda: select_if_empty(page, "#slxOperMethod", DATA["operation"])),
        ("Đại lý", lambda: select_if_empty(page, "#slxAgent", DATA["agent_search"])),
        ("Booking", lambda: fill_always(
            page.locator("#txtBookNo .dx-texteditor-input"), job["booking"]
        )),
        ("Container", lambda: fill_always(
            page.locator("#txtContainerNo .dx-texteditor-input"), job["container"]
        )),
    ]
    if job.get("iso"):
        fields.append(("ISO", lambda: select_if_empty(page, "#slxIsoBooking", job["iso"])))
    if job.get("seal"):
        fields.append(("Seal", lambda: fill_always(
            page.locator("#txtSealNo .dx-texteditor-input"), job["seal"]
        )))
    if job.get("vessel"):
        fields.append(("Vessel", lambda: select_if_empty(page, "#slxVessel", job["vessel"])))
    fields.extend([
        ("Cảng đi", lambda: select_port_if_needed(
            page, "#slxPortFrom", job.get("port_from") or DATA["port_from_search"]
        )),
        ("Cảng đến", lambda: select_port_if_needed(
            page, "#slxPortTo", job.get("port_to") or DATA["port_to_search"]
        )),
        ("Nơi xác nhận", lambda: fill_if_empty(page.locator("#txtCertifiedPlace .dx-texteditor-input"), DATA["certified_place"])),
        ("Max Gross", lambda: fill_always(page.locator("#numMaxGross").get_by_role("spinbutton"), DATA["max_gross"])),
        ("Gross Weight / VGM", lambda: fill_always(page.locator("#numGrossWeight").get_by_role("spinbutton"), DATA["gross_weight"])),
        ("Xác nhận", lambda: check_if_needed(page.locator("#chkConfirm"))),
    ])
    for name, action in fields:
        if not run_field(page, toolbar, name, action):
            return False
    return True

def run(toolbar, jobs):
    """Chạy tuần tự các công việc đã chọn cho cảng HICT.

    Browser/context được tạo cho mỗi lần chạy và luôn được đóng trong
    ``finally``. HICT đăng nhập, mở biểu mẫu và chuẩn bị thông tin khách hàng
    một lần. Mỗi container được điền rồi chờ người dùng kiểm tra và tự lưu;
    khi tiếp tục, biểu mẫu mới được tạo cho container kế tiếp.

    Args:
        toolbar: Toolbar chia sẻ các event điều khiển và hàng đợi trạng thái.

    Raises:
        StopRequested: Được xử lý tại đây để kết thúc bình thường khi STOP.
        Exception: Lỗi không xử lý được sẽ truyền về worker của toolbar.
    """
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            try:
                page = context.new_page()
                install_popup_watchers(context, page, toolbar)

                if not run_stage(page, toolbar, "Đăng nhập HICT", lambda: login(page, toolbar)):
                    raise RuntimeError("Không thể đăng nhập HICT.")
                # wait_for_user(
                #     toolbar,
                #     "Nếu HICT yêu cầu OTP, hãy xác thực trên trình duyệt rồi nhấn PLAY.",
                # )
                if not run_stage(
                    page, toolbar, "Mở đăng ký giao container",
                    lambda: open_registration(page),
                ):
                    raise RuntimeError("Không thể mở biểu mẫu đăng ký HICT.")
                if not run_stage(
                    page, toolbar, "Thông tin khách hàng",
                    lambda: customer_information(page, jobs, toolbar),
                ):
                    raise RuntimeError("Không thể lưu thông tin khách hàng.")

                for index, job in enumerate(jobs, start=1):
                    if index > 1 and not run_stage(
                        page,
                        toolbar,
                        "Tạo biểu mẫu container mới",
                        lambda: page.get_by_role(
                            "button", name="Tạo mới", exact=True
                        ).click(),
                    ):
                        raise RuntimeError("Không thể tạo biểu mẫu container mới.")

                    post_status(
                        toolbar,
                        f"Đang xử lý {index}/{len(jobs)}: {job['container']} "
                        f"(Booking {job['booking']})",
                    )
                    if not container_fields(page, toolbar, job):
                        raise RuntimeError(
                            f"Không hoàn tất dữ liệu container {job['container']}."
                        )
                    wait_for_user(
                        toolbar,
                        f"Kiểm tra container {job['container']}, tự bấm Lưu trên "
                        "website, rồi nhấn PLAY để tiếp tục.",
                    )
                post_status(
                    toolbar,
                    f"Đã xử lý xong {len(jobs)} container. Nhấn STOP để đóng trình duyệt.",
                )
                while not toolbar.stop_event.wait(0.2):
                    pass
            finally:
                context.close()
                browser.close()
    except StopRequested:
        post_status(toolbar, "Đã nhận lệnh STOP.")
