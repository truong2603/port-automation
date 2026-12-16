from playwright.sync_api import sync_playwright
from config.hict_config import URL, DATA
from common.constants import TIMEOUT
from common.helpers import (
    StopRequested, wait_for_user, post_status,
    fill_if_empty, fill_always, kilograms_to_tons, select_if_empty,
    select_port_if_needed, fill_force,
    check_if_needed, install_popup_watchers, run_field, run_stage,
)

def login(page, toolbar):
    post_status(toolbar, "Đang mở website HICT...")
    page.goto(URL, wait_until="domcontentloaded", timeout=TIMEOUT)
    page.locator("#LoginForm #Username").wait_for(state="visible", timeout=TIMEOUT)
    if not DATA["password"]:
        raise RuntimeError("Chưa thiết lập HICT_PASSWORD trong biến môi trường.")
    page.locator("#LoginForm #Username").fill(DATA["username"])
    page.locator("#LoginForm #Password").fill(DATA["password"])
    page.get_by_role("button", name="Đăng nhập").click()
    page.wait_for_timeout(2000)

def open_registration(page):
    page.get_by_role("link", name="CONTAINER HÀNG XUẤT").click()
    page.get_by_text("Đăng ký Giao cont hàng cho cảng", exact=False).click()
    page.wait_for_load_state("domcontentloaded")

def customer_information(page, jobs, toolbar):
    if not jobs:
        raise ValueError("Chưa có container nào được chọn.")

    fill_if_empty(page.locator("#CUS_TAXFILENO"), jobs[0]["mst"])
    fill_force(page.locator("#ITEM_COUNT"), len(jobs))

    page.locator(".panel-body > div:nth-child(3)").first.click()
    # wait_for_user(
    #     toolbar,
    #     "Kiểm tra thông tin khách hàng và MST trên website. Nhấn PLAY để tiếp tục lưu.",
    # )
    page.get_by_role("button", name="Lưu thông tin").click()
    page.get_by_role("columnheader", name="Column ORDER DETAIL NO").click()
    page.locator("#slxOperMethod").wait_for(state="visible", timeout=TIMEOUT)

def container_fields(page, toolbar, job):
    type_cont = str(job.get("type_cont") or "").strip().upper().replace(" ", "")
    iso_type = {
        "40HC": "40HC",
        "40": "40DC",
        "20": "20DC",
        "45": "45HC",
    }.get(type_cont, type_cont)
    max_gross = "30.5" if type_cont == "20" else "32.5"

    fields = [
        (
            "Phương án hạ",
            lambda: select_if_empty(page, "#slxOperMethod", DATA["operation"]),
        ),
    ]
    if job.get("vessel"):
        fields.append((
            "Đại lý",
            lambda: select_if_empty(page, "#slxAgent", job["vessel"]),
        ))
    if job.get("booking"):
        fields.append((
            "Booking",
            lambda: fill_if_empty(
                page.locator("#txtBookNo .dx-texteditor-input"), job["booking"]
            ),
        ))
    if job.get("container"):
        fields.append((
            "Container",
            lambda: fill_if_empty(
                page.locator("#txtContainerNo .dx-texteditor-input"), job["container"]
            ),
        ))
    if iso_type:
        fields.append((
            "ISO",
            lambda: select_if_empty(page, "#slxIsoBooking", iso_type),
        ))
    if job.get("seal"):
        fields.append((
            "Seal",
            lambda: fill_if_empty(
                page.locator("#txtSealNo .dx-texteditor-input"), job["seal"]
            ),
        ))
    if job.get("ship_name"):
        fields.append((
            "Tên tàu",
            lambda: select_if_empty(page, "#slxVessel", job["ship_name"]),
        ))
    if job.get("port_transship"):
        fields.append((
            "Cảng đi",
            lambda: select_port_if_needed(
                page, "#slxPortFrom", job["port_transship"]
            ),
        ))
    if job.get("port_to"):
        fields.append((
            "Cảng đến",
            lambda: select_port_if_needed(page, "#slxPortTo", job["port_to"]),
        ))
    if job.get("vgm"):
        fields.append((
            "Gross Weight / VGM",
            lambda: fill_always(
                page.locator("#numGrossWeight").get_by_role("spinbutton"),
                kilograms_to_tons(job["vgm"]),
            ),
        ))
    fields.extend([
        (
            "Nơi xác nhận",
            lambda: fill_if_empty(
                page.locator("#txtCertifiedPlace .dx-texteditor-input"),
                DATA["certified_place"],
            ),
        ),
        (
            "Max Gross",
            lambda: fill_always(
                page.locator("#numMaxGross").get_by_role("spinbutton"), max_gross
            ),
        ),
        (
            "Phương tiện",
            lambda: select_if_empty(
                page, "#slxTransportType", "- Truck"
            ),
        ),
        ("Xác nhận", lambda: check_if_needed(page.locator("#chkConfirm"))),
    ])
    for name, action in fields:
        if not run_field(page, toolbar, name, action):
            return False
    return True

def save_container(page, toolbar):
    page.get_by_role("button", name="Lưu", exact=True).click()
    ok_button = page.get_by_role("button", name="ok")
    ok_button.wait_for(state="visible", timeout=TIMEOUT)
    page.get_by_role("button", name="ok").click()
    ok_button.wait_for(state="hidden", timeout=TIMEOUT)
    # Release the pause raised by the watcher for this expected success popup.
    toolbar.resume_event.set()

def declare_customs(page, toolbar, job, update_all):
    """Khai báo số quản lý cho container và cập nhật hàng loạt nếu cần."""

    close_button = page.get_by_role("button", name="Đóng")
    close_button.wait_for(state="visible", timeout=TIMEOUT)
    close_button.click()

    post_status(toolbar, "Đang mở tác vụ khai báo tờ khai hải quan...")
    customs_button = page.get_by_role(
        "button",
        name="Khai báo tờ khai/Số quản lý h",
        exact=False,
    )
    customs_button.wait_for(state="visible", timeout=TIMEOUT)
    customs_button.click()
    page.get_by_role("tablist").get_by_text("Số quản lý hàng hóa").click()
    
    add_button = page.locator("#tab-customs-cntr-cargo").get_by_role(
        "button", name="Thêm mới", exact=True
    )
    add_button.click()
    container_field = page.locator("#CustomsCntrCargoItemNoCreate")
    container_field.wait_for(state="visible", timeout=TIMEOUT)
    container_field.click()
    page.get_by_text(job["container"], exact=True).click()
    page.get_by_role("button", name="Select").click()
    booking_field = page.locator("#CustomsCntrCargoBookNoCreate")
    booking_field.click()
    booking_field.press("ControlOrMeta+c")
    customs_id_field = page.locator("#CustomsCntrCargoIdCreate")
    customs_id_field.click()
    customs_id_field.fill(str(job["booking"]))

    # wait_for_user(
    #     toolbar,
    #     "Kiểm tra thông tin khai báo hải quan. Nhấn PLAY để xác nhận lưu.",
    # )
    page.get_by_role("button", name="Lưu", exact=True).click()

    if update_all:
        page.get_by_role("button", name="Cập nhật hàng loạt", exact=True).click()
        page.get_by_role("button", name="Xác nhận", exact=True).click()

    ok_button = page.get_by_role("button", name="ok")
    ok_button.wait_for(state="visible", timeout=TIMEOUT)
    ok_button.click()
    page.get_by_role("button", name="Đóng").click()
    page.get_by_role("button", name="Quay về lô đăng ký").click()
    post_status(toolbar, "Đã lưu khai báo tờ khai hải quan.")

def run(toolbar, jobs):
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=False,
                args=["--start-maximized"],
            )
            context = browser.new_context(no_viewport=True)
            try:
                page = context.new_page()
                install_popup_watchers(context, page, toolbar)

                if not run_stage(page, toolbar, "Đăng nhập HICT", lambda: login(page, toolbar)):
                    raise RuntimeError("Không thể đăng nhập HICT.")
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
                        f"Kiểm tra thông tin container {job['container']}. "
                        "Nhấn PLAY để tự động lưu và tiếp tục.",
                    )
                    if not run_stage(
                        page,
                        toolbar,
                        f"Lưu container {job['container']}",
                        lambda: save_container(page, toolbar),
                    ):
                        raise RuntimeError(
                            f"Không thể lưu container {job['container']}."
                        )
                    if index < len(jobs) and not run_stage(
                        page,
                        toolbar,
                        "Tạo biểu mẫu container mới",
                        lambda: page.get_by_role(
                            "button", name="Tạo mới"
                        ).click(),
                    ):
                        raise RuntimeError("Không thể tạo biểu mẫu container mới.")

                if not run_stage(
                    page,
                    toolbar,
                    "Khai báo tờ khai / Số quản lý hải quan",
                    lambda: declare_customs(
                        page, toolbar, jobs[-1], update_all=len(jobs) > 1
                    ),
                ):
                    raise RuntimeError("Không hoàn tất khai báo tờ khai hải quan.")
                post_status(
                    toolbar,
                    f"Đã xử lý xong {len(jobs)} container và khai báo hải quan. "
                    "Nhấn STOP để đóng trình duyệt.",
                )
                while not toolbar.stop_event.wait(0.2):
                    pass
            finally:
                context.close()
                browser.close()
    except StopRequested:
        post_status(toolbar, "Đã nhận lệnh STOP.")
